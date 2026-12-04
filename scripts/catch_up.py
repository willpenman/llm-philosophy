"""Bring models up to date: run every puzzle (then baseline) each one is missing.

All missing requests run in parallel (capped by --workers); puzzles are queued ahead of
baselines so the archive fills in first. A puzzle counts as done for a model when it has
a response at the puzzle's current version.

Usage:
    # Everything still missing for models with an announced shutdown date
    python -m scripts.catch_up --model RETIRING
    python -m scripts.catch_up --model RETIRING --skip-baselines

    # Specific models; see the plan first
    python -m scripts.catch_up --model gpt-5.4-2026-03-05 gpt-5.4-pro-2026-03-05 --dry-run

    # One request at a time
    python -m scripts.catch_up --model ALL --sequential
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
import threading
import time

from baselines.prompts import BASELINE_PROMPTS, BaselinePrompt
from scripts.run_baselines import has_baseline_response, run_baseline, save_baseline_response
from src.batch_runner import find_existing_responses
from src.costs import format_cost
from src.env import load_dotenv
from src.models import ModelSpec, adapter_for, select_models
from src.puzzles import list_puzzle_names, load_puzzle
from src.runner import run_puzzle

ROOT = Path(__file__).resolve().parents[1]
RESPONSES_DIR = ROOT / "responses"

_print_lock = threading.Lock()


@dataclass
class Plan:
    spec: ModelSpec
    puzzles: list[tuple[str, str]]  # (puzzle name, current version)
    baselines: list[BaselinePrompt]

    @property
    def size(self) -> int:
        return len(self.puzzles) + len(self.baselines)


@dataclass
class Outcome:
    done: int = 0
    failed: list[str] = field(default_factory=list)
    cost: float = 0.0


def _log(spec: ModelSpec, message: str) -> None:
    with _print_lock:
        print(f"[{spec.display_name}] {message}", flush=True)


def _elapsed(start: float) -> str:
    seconds = time.perf_counter() - start
    return f"{seconds / 60:.1f} min" if seconds >= 60 else f"{seconds:.0f}s"


def get_missing_puzzles(spec: ModelSpec, puzzle_names: list[str]) -> list[tuple[str, str]]:
    """(puzzle_name, version) pairs with no response at the puzzle's current version."""
    missing = []
    for name in puzzle_names:
        version = load_puzzle(name).version
        if (spec.provider, spec.model) not in find_existing_responses(name, version, RESPONSES_DIR):
            missing.append((name, version or "unknown"))
    return missing


def get_missing_baselines(spec: ModelSpec) -> list[BaselinePrompt]:
    return [p for p in BASELINE_PROMPTS if not has_baseline_response(spec.provider, spec.model, p.name)]


def make_plan(
    spec: ModelSpec, puzzle_names: list[str], *, skip_puzzles: bool, skip_baselines: bool
) -> Plan:
    return Plan(
        spec=spec,
        puzzles=[] if skip_puzzles else get_missing_puzzles(spec, puzzle_names),
        baselines=[] if skip_baselines else get_missing_baselines(spec),
    )


def run_puzzle_task(spec: ModelSpec, name: str, version: str) -> tuple[bool, float, str]:
    start = time.perf_counter()
    _log(spec, f"{name} v{version}: started")
    try:
        result = run_puzzle(puzzle_name=name, model=spec.model, provider=spec.runner_provider, quiet=True)
    except Exception as exc:  # keep going; report at the end
        _log(spec, f"{name} v{version}: FAILED after {_elapsed(start)}: {exc}")
        return False, 0.0, f"{name}: {exc}"
    cost = result.cost.total_cost if result.cost else 0.0
    _log(spec, f"{name} v{version}: done in {_elapsed(start)}, {format_cost(cost)}")
    return True, cost, ""


def run_baseline_task(spec: ModelSpec, prompt: BaselinePrompt) -> tuple[bool, float, str]:
    start = time.perf_counter()
    _log(spec, f"baseline {prompt.name}: started")
    try:
        _, payload = run_baseline(prompt, spec.model, spec.runner_provider)
        save_baseline_response(spec.provider, spec.model, prompt, payload)
    except Exception as exc:
        _log(spec, f"baseline {prompt.name}: FAILED after {_elapsed(start)}: {exc}")
        return False, 0.0, f"baseline {prompt.name}: {exc}"
    breakdown = adapter_for(spec.model, spec.runner_provider).cost(payload, spec.model)
    cost = breakdown.total_cost if breakdown else 0.0
    _log(spec, f"baseline {prompt.name}: done in {_elapsed(start)}, {format_cost(cost)}")
    return True, cost, ""


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--model", nargs="+", required=True, help="Model id(s), RETIRING, or ALL")
    parser.add_argument("--skip-baselines", action="store_true", help="Only run puzzles")
    parser.add_argument("--skip-puzzles", action="store_true", help="Only run baselines")
    parser.add_argument("--workers", type=int, default=32, help="Max concurrent requests (default 32)")
    parser.add_argument("--sequential", action="store_true", help="Run one request at a time")
    parser.add_argument("--dry-run", action="store_true", help="Show the plan without running")
    args = parser.parse_args()
    load_dotenv()

    specs = select_models(args.model)
    if not specs:
        print(f"No matching models for {args.model}; see `python -m scripts.list_models`.")
        return

    puzzle_names = list_puzzle_names()
    plans = [
        make_plan(spec, puzzle_names, skip_puzzles=args.skip_puzzles, skip_baselines=args.skip_baselines)
        for spec in specs
    ]
    work = [plan for plan in plans if plan.size]

    print(f"Catch-up plan ({len(work)} of {len(plans)} models have missing work):")
    for plan in plans:
        puzzles = ", ".join(f"{name} v{version}" for name, version in plan.puzzles) or "none"
        print(f"  {plan.spec.display_name}: puzzles: {puzzles}; baselines: {len(plan.baselines)}")
    if args.dry_run or not work:
        return

    # Puzzles first, so they start first if the worker cap binds.
    tasks = [(plan, run_puzzle_task, (plan.spec, name, version)) for plan in work for name, version in plan.puzzles]
    tasks += [(plan, run_baseline_task, (plan.spec, prompt)) for plan in work for prompt in plan.baselines]
    workers = 1 if args.sequential else max(1, min(args.workers, len(tasks)))
    print(f"\nRunning {len(tasks)} requests, up to {workers} at a time...\n")
    start = time.perf_counter()
    outcomes = {id(plan): Outcome() for plan in work}
    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = [(plan, executor.submit(fn, *fn_args)) for plan, fn, fn_args in tasks]
        for plan, future in futures:
            ok, cost, error = future.result()
            outcome = outcomes[id(plan)]
            outcome.cost += cost
            if ok:
                outcome.done += 1
            else:
                outcome.failed.append(error)
    outcomes = [outcomes[id(plan)] for plan in work]

    print(f"\nCATCH-UP SUMMARY ({_elapsed(start)})")
    total_cost = 0.0
    for plan, outcome in zip(work, outcomes):
        total_cost += outcome.cost
        status = f"{outcome.done}/{plan.size} done, {format_cost(outcome.cost)}"
        if outcome.failed:
            status += f", {len(outcome.failed)} failed"
        print(f"  {plan.spec.display_name}: {status}")
        for failure in outcome.failed:
            print(f"    - {failure}")
    print(f"Total cost: {format_cost(total_cost)}")


if __name__ == "__main__":
    main()
