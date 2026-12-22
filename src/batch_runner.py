"""Batch runner for executing puzzles against multiple models."""

from __future__ import annotations

from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from enum import Enum
import json
from pathlib import Path
import threading
import time
from typing import Any, Callable

from src.models import ModelSpec, unreachable_models
from src.puzzles import current_name
from src.runner import RunResult, run_puzzle
from src.display import BatchDisplayManager, aggregate_costs
from src.storage import is_complete_record


class ExecutionMode(Enum):
    SEQUENTIAL = "sequential"
    PARALLEL_PROVIDER = "parallel-provider"
    PARALLEL_ALL = "parallel-all"


class RunStatus(Enum):
    PENDING = "pending"
    STARTED = "started"
    RECEIVING = "receiving"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


@dataclass
class ModelRunResult:
    """Result of running a single model."""

    spec: ModelSpec
    status: RunStatus
    run_result: RunResult | None = None
    error: str | None = None
    duration_seconds: float = 0.0


def find_existing_responses(
    puzzle_name: str,
    puzzle_version: str | None,
    responses_dir: Path,
) -> set[tuple[str, str]]:
    """Find all (provider, model) pairs that already have responses for this puzzle+version.

    Args:
        puzzle_name: The puzzle name to check
        puzzle_version: The puzzle version to match (None matches any version)
        responses_dir: Base directory for responses (typically "responses/")

    Returns:
        Set of (provider, model) tuples that have existing responses
    """
    existing: set[tuple[str, str]] = set()
    puzzle_name = current_name(puzzle_name)

    if not responses_dir.exists():
        return existing

    # Iterate through all responses.jsonl files
    for jsonl_path in responses_dir.rglob("responses.jsonl"):
        # Extract provider and model from path: responses/{provider}/{model}/responses.jsonl
        try:
            rel_parts = jsonl_path.relative_to(responses_dir).parts
        except ValueError:
            continue
        if len(rel_parts) < 3:
            continue
        provider, model = rel_parts[0], rel_parts[1]

        # Scan the JSONL file for matching puzzle+version
        try:
            with jsonl_path.open("r", encoding="utf-8") as f:
                for line in f:
                    try:
                        record = json.loads(line)
                        if current_name(record.get("puzzle_name")) != puzzle_name:
                            continue
                        if puzzle_version is not None:
                            if record.get("puzzle_version") != puzzle_version:
                                continue
                        if not is_complete_record(record):
                            continue
                        # Found a match!
                        existing.add((provider, model))
                        break  # Only need one match per file
                    except json.JSONDecodeError:
                        continue
        except OSError:
            continue

    return existing


def run_single_model(
    spec: ModelSpec,
    puzzle_name: str,
    *,
    status_callback: Callable[[ModelSpec, RunStatus], None] | None = None,
    quiet: bool = False,
) -> ModelRunResult:
    """Execute a single model run and return the result.

    Args:
        spec: The model specification
        puzzle_name: Name of the puzzle to run
        status_callback: Optional callback for status updates
        quiet: If True, suppress streaming output (for parallel modes)
    """
    # Report started
    if status_callback:
        status_callback(spec, RunStatus.STARTED)

    first_data_event = threading.Event()

    def on_first_data() -> None:
        if first_data_event.is_set():
            return
        first_data_event.set()
        if status_callback:
            status_callback(spec, RunStatus.RECEIVING)

    start_time = time.perf_counter()

    try:
        # Streaming follows the provider default (needed to avoid read timeouts on long
        # responses); `quiet` only suppresses console output.
        result = run_puzzle(
            puzzle_name=puzzle_name,
            model=spec.model,
            provider=spec.runner_provider,
            quiet=quiet,
            on_first_data=on_first_data,
        )

        duration = time.perf_counter() - start_time

        return ModelRunResult(
            spec=spec,
            status=RunStatus.COMPLETED,
            run_result=result,
            duration_seconds=duration,
        )
    except Exception as e:
        duration = time.perf_counter() - start_time
        return ModelRunResult(
            spec=spec,
            status=RunStatus.FAILED,
            error=str(e),
            duration_seconds=duration,
        )


def _print_status(spec: ModelSpec, status: RunStatus, extra: str = "") -> None:
    """Print a status line for a model."""
    status_labels = {
        RunStatus.PENDING: "[PENDING] ",
        RunStatus.STARTED: "[STARTED] ",
        RunStatus.RECEIVING: "[RECEIVING]",
        RunStatus.COMPLETED: "[DONE]    ",
        RunStatus.FAILED: "[FAILED]  ",
        RunStatus.SKIPPED: "[SKIPPED] ",
    }
    label = status_labels.get(status, "[?]       ")
    suffix = f" {extra}" if extra else ""
    print(f"{label} {spec.display_name}{suffix}")


def run_sequential(
    specs: list[ModelSpec],
    puzzle_name: str,
) -> list[ModelRunResult]:
    """Run models one at a time in sequence."""
    results: list[ModelRunResult] = []

    for i, spec in enumerate(specs):
        print(f"\n[{i + 1}/{len(specs)}] Running {spec.display_name}...")
        result = run_single_model(spec, puzzle_name, quiet=False)
        results.append(result)

        if result.status == RunStatus.COMPLETED:
            print(f"  Completed in {result.duration_seconds:.1f}s")
        else:
            print(f"  Failed: {result.error}")

    return results


def run_parallel_by_provider(
    specs: list[ModelSpec],
    puzzle_name: str,
    display: BatchDisplayManager | None = None,
) -> list[ModelRunResult]:
    """Run one model at a time per provider (5 concurrent streams)."""
    # Group specs by runner_provider
    by_provider: dict[str, list[ModelSpec]] = defaultdict(list)
    for spec in specs:
        by_provider[spec.runner_provider].append(spec)

    all_results: list[ModelRunResult] = []
    results_lock = threading.Lock()

    def status_callback(spec: ModelSpec, status: RunStatus) -> None:
        if display:
            display.update(spec, status)
        else:
            _print_status(spec, status)

    def run_provider_queue(provider: str, queue: list[ModelSpec]) -> list[ModelRunResult]:
        """Run all models in a single provider's queue sequentially."""
        provider_results: list[ModelRunResult] = []
        for spec in queue:
            result = run_single_model(
                spec,
                puzzle_name,
                status_callback=status_callback,
                quiet=True,
            )
            if display:
                if result.status == RunStatus.COMPLETED:
                    display.update(spec, RunStatus.COMPLETED)
                elif result.status == RunStatus.FAILED:
                    display.update(spec, RunStatus.FAILED, error=result.error)
            else:
                if result.status == RunStatus.COMPLETED:
                    _print_status(spec, RunStatus.COMPLETED, f"({result.duration_seconds:.1f}s)")
                else:
                    _print_status(spec, RunStatus.FAILED, result.error or "")
            provider_results.append(result)
        return provider_results

    # Use ThreadPoolExecutor to run provider queues in parallel
    with ThreadPoolExecutor(max_workers=len(by_provider)) as executor:
        futures = {
            executor.submit(run_provider_queue, provider, queue): provider
            for provider, queue in by_provider.items()
        }

        for future in as_completed(futures):
            provider = futures[future]
            try:
                provider_results = future.result()
                with results_lock:
                    all_results.extend(provider_results)
            except Exception as e:
                if not display:
                    print(f"[ERROR] Provider {provider} failed: {e}")

    return all_results


def run_parallel_all(
    specs: list[ModelSpec],
    puzzle_name: str,
    max_workers: int = 30,
    display: BatchDisplayManager | None = None,
) -> list[ModelRunResult]:
    """Run all models in parallel (up to max_workers)."""
    all_results: list[ModelRunResult] = []
    results_lock = threading.Lock()

    def status_callback(spec: ModelSpec, status: RunStatus) -> None:
        if display:
            display.update(spec, status)
        else:
            _print_status(spec, status)

    def run_model(spec: ModelSpec) -> ModelRunResult:
        result = run_single_model(
            spec,
            puzzle_name,
            status_callback=status_callback,
            quiet=True,
        )
        if display:
            if result.status == RunStatus.COMPLETED:
                display.update(spec, RunStatus.COMPLETED)
            elif result.status == RunStatus.FAILED:
                display.update(spec, RunStatus.FAILED, error=result.error)
        else:
            if result.status == RunStatus.COMPLETED:
                _print_status(spec, RunStatus.COMPLETED, f"({result.duration_seconds:.1f}s)")
            else:
                _print_status(spec, RunStatus.FAILED, result.error or "")
        return result

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {executor.submit(run_model, spec): spec for spec in specs}

        for future in as_completed(futures):
            spec = futures[future]
            try:
                result = future.result()
                with results_lock:
                    all_results.append(result)
            except Exception as e:
                with results_lock:
                    all_results.append(
                        ModelRunResult(
                            spec=spec,
                            status=RunStatus.FAILED,
                            error=str(e),
                        )
                    )

    return all_results


def print_summary(results: list[ModelRunResult], skipped_count: int = 0) -> None:
    """Print final summary of batch run."""
    completed = [r for r in results if r.status == RunStatus.COMPLETED]
    failed = [r for r in results if r.status == RunStatus.FAILED]

    total_duration = sum(r.duration_seconds for r in results)

    print("\n" + "=" * 60)
    print("BATCH RUN SUMMARY")
    print("=" * 60)
    print(f"Completed: {len(completed)}")
    print(f"Failed:    {len(failed)}")
    if skipped_count > 0:
        print(f"Skipped:   {skipped_count}  (resume mode)")
    print(f"Total:     {len(results) + skipped_count}")
    print(f"\nTotal Duration: {total_duration:.1f}s")

    if failed:
        print("\nFailed Models:")
        for r in failed:
            print(f"  - {r.spec.display_name}: {r.error}")


def run_batch(
    puzzle_name: str,
    puzzle_version: str | None,
    specs: list[ModelSpec],
    mode: ExecutionMode,
    responses_dir: Path,
    *,
    resume: bool = False,
    dry_run: bool = False,
) -> list[ModelRunResult]:
    """Main entry point for batch execution.

    Args:
        puzzle_name: Name of the puzzle to run
        puzzle_version: Version of the puzzle (for resume checking)
        specs: List of model specs to run
        mode: Execution mode
        responses_dir: Base directory for responses
        resume: If True, skip models with existing responses
        dry_run: If True, just print what would be run

    Returns:
        List of results from executed models
    """
    skipped_count = 0
    skipped_models: list[str] = []

    # Handle resume mode
    if resume:
        existing = find_existing_responses(puzzle_name, puzzle_version, responses_dir)
        specs_to_run = []
        for spec in specs:
            if (spec.provider, spec.model) in existing:
                skipped_models.append(spec.display_name)
                skipped_count += 1
            else:
                specs_to_run.append(spec)
        specs = specs_to_run

    if not specs:
        print("No models to run.")
        return []

    if dry_run:
        print(f"\nWould run {len(specs)} models:")
        for spec in specs:
            print(f"  - {spec.display_name} ({spec.provider}/{spec.model})")
        # Show skipped models (resume mode)
        if skipped_models:
            print(f"\nSkipping {len(skipped_models)} models with existing responses:")
            for name in skipped_models:
                print(f"  - {name}")
        # Show unreachable models that were excluded
        unreachable = unreachable_models()
        if unreachable:
            print(f"\nNot running {len(unreachable)} models that have some responses (are now unreachable):")
            for spec in unreachable:
                print(f"  - {spec.display_name} ({spec.provider}/{spec.model})")
        return []

    # Execute based on mode
    if mode == ExecutionMode.SEQUENTIAL:
        print(f"\nRunning {len(specs)} models in {mode.value} mode...")
        results = run_sequential(specs, puzzle_name)
        print_summary(results, skipped_count)
    elif mode == ExecutionMode.PARALLEL_PROVIDER:
        skip_version = puzzle_version or "undefined"
        skipped_message = (
            f"{skipped_count} skipped since already has response for version {skip_version}"
            if skipped_count > 0
            else None
        )
        display = BatchDisplayManager(
            specs=specs,
            puzzle_name=puzzle_name,
            skipped_models=skipped_models,
            skipped_message=skipped_message,
            show_current_model=True,
        )
        display.start()
        results = run_parallel_by_provider(specs, puzzle_name, display=display)
        total_cost = aggregate_costs(results)
        display.finalize(total_cost=total_cost)
    elif mode == ExecutionMode.PARALLEL_ALL:
        skip_version = puzzle_version or "undefined"
        skipped_message = (
            f"{skipped_count} skipped since already has response for version {skip_version}"
            if skipped_count > 0
            else None
        )
        display = BatchDisplayManager(
            specs=specs,
            puzzle_name=puzzle_name,
            skipped_models=skipped_models,
            skipped_message=skipped_message,
            show_current_model=False,  # Too many concurrent for "Now:" to be useful
        )
        display.start()
        results = run_parallel_all(specs, puzzle_name, display=display)
        total_cost = aggregate_costs(results)
        display.finalize(total_cost=total_cost)
    else:
        raise ValueError(f"Unknown execution mode: {mode}")

    return results
