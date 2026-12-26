"""Run baseline prompts for all models or a specific model.

Usage:
    python -m scripts.run_baselines --model claude-opus-4-6
    python -m scripts.run_baselines --model ALL
    python -m scripts.run_baselines --model ALL --providers anthropic openai
    python -m scripts.run_baselines --model RETIRING
    python -m scripts.run_baselines --model gpt-6.2-astra --sequential   # one request at a time
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import threading
import time
from typing import Any, Callable
from uuid import uuid4

from baselines.prompts import BASELINE_PROMPTS, BASELINE_SYSTEM_PROMPT, BaselinePrompt
from src.env import load_dotenv
from src.models import ADAPTERS, adapter_for, select_models, unreachable_models
from src.providers.base import PartialResponse, RunOptions, check_finished, check_served_model, is_finished
from src.rate_limits import paced, sent_at
from src.storage import is_complete_record, utc_now_iso


ROOT = Path(__file__).resolve().parents[1]
BASELINES_DIR = ROOT / "baselines" / "responses"

_print_lock = threading.Lock()
_save_lock = threading.Lock()  # parallel runs append to the same responses.jsonl


def build_baseline_request(prompt: BaselinePrompt, model: str, runner_provider: str | None = None) -> dict[str, Any]:
    """The request, with the model's defaults, streaming included."""
    adapter = adapter_for(model, runner_provider)
    return adapter.build_request(
        system_prompt=BASELINE_SYSTEM_PROMPT,
        user_prompt=prompt.text,
        model=model,
        options=RunOptions(),
        stream=adapter.default_stream,
    )


def run_baseline(
    prompt: BaselinePrompt,
    model: str,
    runner_provider: str | None = None,
    on_send: Callable[[float], None] | None = None,
    request: dict[str, Any] | None = None,
) -> tuple[str, dict[str, Any]]:
    """Run one baseline prompt with the model's defaults; return (output text, payload).

    Sent the way puzzle runs are, including streaming where the provider streams by default
    (a non-streamed answer sends nothing until it's done, so long thinking hit read timeouts).
    Paced like puzzle runs; `on_send` gets the seconds waited for the rate limit.
    """
    adapter = adapter_for(model, runner_provider)
    request = request or build_baseline_request(prompt, model, runner_provider)
    with paced(adapter, model, request) as waited:
        if on_send is not None:
            on_send(waited)
        sent = adapter.send(request, api_key=adapter.require_api_key(), stream=adapter.default_stream)
    check_served_model(adapter, model, sent.payload)
    return sent.output_text, sent.payload


def save_baseline_response(
    provider: str,
    model: str,
    prompt: BaselinePrompt,
    response_payload: dict[str, Any],
    *,
    request: dict[str, Any],
    started_at: str,
    runner_provider: str | None = None,
    error: str | None = None,
) -> Path:
    """Append a baseline record, with the same request and `derived` details as a puzzle run's."""
    completed_at = utc_now_iso()
    model_dir = BASELINES_DIR / provider / model
    model_dir.mkdir(parents=True, exist_ok=True)

    responses_file = model_dir / "responses.jsonl"

    adapter = adapter_for(model, runner_provider)
    price_schedule = adapter.price_schedule(model)
    record = {
        "run_id": uuid4().hex,
        "created_at": started_at,
        "provider": provider,
        "model": model,
        "prompt_name": prompt.name,
        "prompt_category": prompt.category,
        "prompt_text": prompt.text,
        "request": request,
        "response": response_payload,
        "derived": {
            "timing": {"request_started_at": started_at, "request_completed_at": completed_at},
            "completed": error is None and is_finished(adapter, response_payload),
            **({"error": error} if error is not None else {}),
            **({"price_schedule": price_schedule} if price_schedule is not None else {}),
            "model_alias": adapter.display_model(model),
            "served_by": adapter.served_by(model, response_payload),
            **adapter.derived_extras(model, request),
        },
    }

    with _save_lock, responses_file.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")

    return responses_file


def run_and_save_baseline(
    prompt: BaselinePrompt,
    model: str,
    *,
    storage_provider: str,
    runner_provider: str | None = None,
    on_send: Callable[[float], None] | None = None,
) -> tuple[str, dict[str, Any]]:
    """run_baseline, then store the answer. A cut-off one is stored as incomplete, then raises."""
    request = build_baseline_request(prompt, model, runner_provider)

    def save(payload: dict[str, Any], error: str | None = None) -> None:
        save_baseline_response(
            storage_provider,
            model,
            prompt,
            payload,
            request=request,
            started_at=sent_at(),
            runner_provider=runner_provider,
            error=error,
        )

    try:
        output_text, payload = run_baseline(prompt, model, runner_provider, on_send=on_send, request=request)
    except PartialResponse as exc:
        save(exc.payload, error=str(exc))
        raise
    save(payload)
    check_finished(adapter_for(model, runner_provider), model, payload)
    return output_text, payload


def completed_baselines() -> set[tuple[str, str, str]]:
    """(provider, model, prompt name) of every complete baseline answer."""
    done = set()
    for path in BASELINES_DIR.glob("*/*/responses.jsonl"):
        provider, model = path.parts[-3:-1]
        with path.open(encoding="utf-8") as handle:
            for line in handle:
                try:
                    record = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if is_complete_record(record):
                    done.add((provider, model, record["prompt_name"]))
    return done


def _log(model: str, message: str) -> None:
    with _print_lock:
        print(f"  [{model}] {message}", flush=True)


def _run_one(model: str, storage_provider: str, runner_provider: str, prompt: BaselinePrompt) -> bool:
    start = time.perf_counter()
    try:
        output_text, _ = run_and_save_baseline(
            prompt,
            model,
            storage_provider=storage_provider,
            runner_provider=runner_provider,
            on_send=lambda waited: _log(
                model, f"{prompt.name}: sent" + (f" (waited {waited:.0f}s for rate limit)" if waited >= 1 else "")
            ),
        )
    except Exception as e:  # keep going; the rest of the run is independent
        _log(model, f"{prompt.name}: ERROR after {time.perf_counter() - start:.0f}s: {e}")
        return False
    _log(model, f"{prompt.name}: done in {time.perf_counter() - start:.0f}s ({len(output_text)} chars)")
    return True


def run_baselines(
    targets: list[tuple[str, str | None, str | None]],
    resume: bool = True,
    dry_run: bool = False,
    sequential: bool = False,
) -> None:
    """Run every baseline prompt for each (model, storage provider, runner provider).

    Like catch-up, all requests start at once and each model's rate limits pace them
    (src/rate_limits.py, via run_baseline); `sequential` sends one at a time.
    """
    done = completed_baselines() if resume else set()
    tasks = []
    for model, storage_provider, runner_provider in targets:
        adapter = adapter_for(model, runner_provider)
        runner_provider = adapter.name
        storage_provider = storage_provider or adapter.storage(model)[0]
        print(f"\nBaselines for {model} ({storage_provider})")
        for prompt in BASELINE_PROMPTS:
            if (storage_provider, model, prompt.name) in done:
                print(f"  [skip] {prompt.name} (already exists)")
            elif dry_run:
                print(f"  [dry-run] {prompt.name}")
            else:
                tasks.append((model, storage_provider, runner_provider, prompt))
    if not tasks:
        return

    workers = 1 if sequential else len(tasks)
    print(f"\nRunning {len(tasks)} baseline requests (up to {workers} at once; per-model rate limits apply)...")
    with ThreadPoolExecutor(max_workers=workers) as executor:
        results = list(executor.map(lambda task: _run_one(*task), tasks))
    failed = results.count(False)
    print(f"\n{len(tasks) - failed} done" + (f", {failed} failed" if failed else ""))


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run baseline prompts for models."
    )
    parser.add_argument(
        "--model",
        nargs="+",
        required=True,
        help="Model name(s), or ALL to run all models",
    )
    parser.add_argument(
        "--providers",
        nargs="+",
        choices=sorted(ADAPTERS),
        default=None,
        help="Filter to specific providers (when using ALL)",
    )
    parser.add_argument(
        "--resume",
        action="store_true",
        default=True,
        help="Skip prompts that already have responses (default: True)",
    )
    parser.add_argument(
        "--no-resume",
        action="store_true",
        help="Run all prompts even if responses exist",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Don't actually run, just show what would be done",
    )
    parser.add_argument(
        "--sequential",
        action="store_true",
        help="Send one request at a time (default: all at once, paced by each model's rate limits)",
    )
    args = parser.parse_args()

    load_dotenv()

    resume = args.resume and not args.no_resume

    # Check if this is a batch run
    is_batch = len(args.model) > 1 or args.model[0] in {"ALL", "RETIRING"}

    if is_batch:
        specs = select_models(args.model, args.providers)

        if not specs:
            print("No models match the specified filters.")
            return

        # Show unreachable models in dry-run mode
        if args.dry_run:
            unreachable = unreachable_models()
            if unreachable:
                print(f"\nNot running {len(unreachable)} unreachable models:")
                for spec in unreachable:
                    print(f"  - {spec.display_name} ({spec.provider}/{spec.model})")
                print()

        targets = [(spec.model, spec.provider, spec.runner_provider) for spec in specs]
    else:
        targets = [(args.model[0], None, None)]
    run_baselines(targets, resume=resume, dry_run=args.dry_run, sequential=args.sequential)

    print("\nDone!")


if __name__ == "__main__":
    main()
