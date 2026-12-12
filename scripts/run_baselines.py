"""Run baseline prompts for all models or a specific model.

Usage:
    python -m scripts.run_baselines --model claude-opus-4-6
    python -m scripts.run_baselines --model ALL
    python -m scripts.run_baselines --model ALL --providers anthropic openai
    python -m scripts.run_baselines --model RETIRING
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Callable
from uuid import uuid4

from baselines.prompts import BASELINE_PROMPTS, BASELINE_SYSTEM_PROMPT, BaselinePrompt
from src.env import load_dotenv
from src.models import ADAPTERS, adapter_for, select_models, unreachable_models
from src.providers.base import RunOptions, check_served_model
from src.rate_limits import paced
from src.storage import utc_now_iso


ROOT = Path(__file__).resolve().parents[1]
BASELINES_DIR = ROOT / "baselines" / "responses"


def run_baseline(
    prompt: BaselinePrompt,
    model: str,
    runner_provider: str | None = None,
    on_send: Callable[[float], None] | None = None,
) -> tuple[str, dict[str, Any]]:
    """Run one baseline prompt (model defaults, no streaming); return (output text, payload).

    Paced like puzzle runs; `on_send` gets the seconds waited for the rate limit.
    """
    adapter = adapter_for(model, runner_provider)
    request = adapter.build_request(
        system_prompt=BASELINE_SYSTEM_PROMPT,
        user_prompt=prompt.text,
        model=model,
        options=RunOptions(),
        stream=False,
    )
    with paced(adapter, model, request) as waited:
        if on_send is not None:
            on_send(waited)
        sent = adapter.send(request, api_key=adapter.require_api_key(), stream=False)
    check_served_model(adapter, model, sent.payload)
    return sent.output_text, sent.payload


def save_baseline_response(
    provider: str,
    model: str,
    prompt: BaselinePrompt,
    response_payload: dict[str, Any],
) -> Path:
    """Save baseline response to JSONL file."""
    model_dir = BASELINES_DIR / provider / model
    model_dir.mkdir(parents=True, exist_ok=True)

    responses_file = model_dir / "responses.jsonl"

    record = {
        "run_id": uuid4().hex,
        "created_at": utc_now_iso(),
        "provider": provider,
        "model": model,
        "prompt_name": prompt.name,
        "prompt_category": prompt.category,
        "prompt_text": prompt.text,
        "response": response_payload,
        "derived": {"served_by": adapter_for(model).served_by(model, response_payload)},
    }

    with responses_file.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False))
        f.write("\n")

    return responses_file


def has_baseline_response(provider: str, model: str, prompt_name: str) -> bool:
    """Check if a baseline response already exists."""
    responses_file = BASELINES_DIR / provider / model / "responses.jsonl"
    if not responses_file.exists():
        return False

    with responses_file.open() as f:
        for line in f:
            try:
                record = json.loads(line)
                if record.get("prompt_name") == prompt_name:
                    return True
            except json.JSONDecodeError:
                continue

    return False


def run_all_baselines_for_model(
    model: str,
    storage_provider: str | None = None,
    runner_provider: str | None = None,
    resume: bool = True,
    dry_run: bool = False,
) -> None:
    """Run all baseline prompts for a single model."""
    adapter = adapter_for(model, runner_provider)
    runner_provider = adapter.name
    storage_provider = storage_provider or adapter.storage(model)[0]

    print(f"\nRunning baselines for {model} ({storage_provider})")

    for prompt in BASELINE_PROMPTS:
        if resume and has_baseline_response(storage_provider, model, prompt.name):
            print(f"  [skip] {prompt.name} (already exists)")
            continue

        if dry_run:
            print(f"  [dry-run] {prompt.name}")
            continue

        try:
            print(f"  [run] {prompt.name}...", end=" ", flush=True)
            output_text, response = run_baseline(prompt, model, runner_provider)
            save_baseline_response(storage_provider, model, prompt, response)
            print(f"done ({len(output_text)} chars)")
        except Exception as e:
            print(f"ERROR: {e}")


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

        for spec in specs:
            run_all_baselines_for_model(
                model=spec.model,
                storage_provider=spec.provider,
                runner_provider=spec.runner_provider,
                resume=resume,
                dry_run=args.dry_run,
            )
    else:
        model = args.model[0]
        run_all_baselines_for_model(
            model=model,
            resume=resume,
            dry_run=args.dry_run,
        )

    print("\nDone!")


if __name__ == "__main__":
    main()
