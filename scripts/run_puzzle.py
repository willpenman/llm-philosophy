"""Run a puzzle on one model, several models, ALL reachable models, or RETIRING models.

Examples:
    python -m scripts.run_puzzle fermi --model gpt-5-mini-2025-08-07
    python -m scripts.run_puzzle fermi --model RETIRING          # models with a shutdown date
    python -m scripts.run_puzzle fermi --model ALL --resume      # skip models already done
    python -m scripts.run_puzzle fermi --model ALL --dry-run     # list what would run
"""

from __future__ import annotations

import argparse
from pathlib import Path

from src.batch_runner import ExecutionMode, run_batch
from src.env import load_dotenv
from src.models import ADAPTERS, select_models
from src.puzzles import load_puzzle
from src.runner import run_puzzle

ROOT = Path(__file__).resolve().parents[1]
PROVIDERS = sorted(ADAPTERS)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("name", help="Puzzle name (filename without .py)")
    parser.add_argument(
        "--model",
        nargs="+",
        required=True,
        help="Model id(s), ALL (every reachable model), or RETIRING (reachable models with an announced shutdown date)",
    )
    parser.add_argument(
        "--provider",
        default=None,
        choices=PROVIDERS,
        help="Force the adapter for a single model, or filter providers in batch mode",
    )
    parser.add_argument("--providers", nargs="+", choices=PROVIDERS, default=None, help="Filter providers (batch mode)")
    parser.add_argument(
        "--mode",
        choices=[mode.value for mode in ExecutionMode],
        default=ExecutionMode.PARALLEL_ALL.value,
        help=(
            "Batch execution mode (default: every model at once, one request each; "
            "parallel-provider runs one model at a time per provider)"
        ),
    )
    parser.add_argument("--resume", action="store_true", help="Skip models that already have this puzzle+version")
    parser.add_argument("--max-output-tokens", type=int, default=None)
    parser.add_argument("--temperature", type=float, default=None)
    parser.add_argument("--top-p", type=float, default=None)
    parser.add_argument("--top-k", type=int, default=None)
    parser.add_argument("--special-settings", default=None, help="Label stored with the run for non-default settings")
    parser.add_argument("--streaming", choices=["true", "false"], default=None, help="Override the provider's streaming default")
    parser.add_argument("--dry-run", action="store_true", help="Record/print requests without sending")
    parser.add_argument(
        "--debug-sse",
        action="store_true",
        help="Write raw stream events under tmp/ and skip request/response storage",
    )
    args = parser.parse_args()
    load_dotenv()

    is_batch = len(args.model) > 1 or args.model[0] in {"ALL", "RETIRING"}
    if is_batch:
        providers = args.providers or ([args.provider] if args.provider else None)
        specs = select_models(args.model, providers)
        if not specs:
            print("No models match the specified filters.")
            return
        run_batch(
            puzzle_name=args.name,
            puzzle_version=load_puzzle(args.name).version,
            specs=specs,
            mode=ExecutionMode(args.mode),
            responses_dir=ROOT / "responses",
            resume=args.resume,
            dry_run=args.dry_run,
        )
        return

    result = run_puzzle(
        puzzle_name=args.name,
        model=args.model[0],
        provider=args.provider,
        max_output_tokens=args.max_output_tokens,
        temperature=args.temperature,
        top_p=args.top_p,
        top_k=args.top_k,
        special_settings=args.special_settings,
        stream=None if args.streaming is None else args.streaming == "true",
        dry_run=args.dry_run,
        debug_sse=args.debug_sse,
    )
    if result.sse_event_path is not None:
        print(f"sse_event_path={result.sse_event_path}")


if __name__ == "__main__":
    main()
