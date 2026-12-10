"""Check which supported models still answer, with one tiny request each. Nothing is stored.

Each probe sends the model's real default request (reasoning, thinking display, streaming) with
a trivial prompt and a small output cap, so a pass means a puzzle run's parameters are accepted
too. A 404 / "not found" is the reliable sign a model is gone (provider model lists lag). So is a
200 from a different model: providers redirect retired ids (xAI sends grok-3 to grok-4.3).
Costs a fraction of a cent per model; pro models take a minute or two.

Usage:
    python -m scripts.probe_models                    # every supported model, incl. unreachable
    python -m scripts.probe_models --model gpt-5.4-2026-03-05 claude-opus-4-7
    python -m scripts.probe_models --provider fireworks
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
import time

from src.env import load_dotenv
from src.models import ModelSpec, adapter_for, all_models
from src.providers.base import RunOptions, ServedModelMismatch, check_served_model

SYSTEM_PROMPT = "You are being checked for availability. Answer in one word."
USER_PROMPT = "Reply with the word: ok"
PROBE_MAX_OUTPUT_TOKENS = 1024
# Error text that means the model itself is gone (vs. billing, quota, or a bad parameter).
GONE_MARKERS = ("redirected", "404", "not found", "not_found", "does not exist", "retired", "not deployed")


@dataclass
class ProbeResult:
    spec: ModelSpec
    ok: bool
    seconds: float
    detail: str

    @property
    def status(self) -> str:
        """ok, gone (model not found), or error (couldn't tell: billing, quota, bad parameter)."""
        if self.ok:
            return "ok"
        return "gone" if any(m in self.detail.lower() for m in GONE_MARKERS) else "error"


def probe(spec: ModelSpec, max_output_tokens: int = PROBE_MAX_OUTPUT_TOKENS) -> ProbeResult:
    adapter = adapter_for(spec.model, spec.runner_provider)
    start = time.monotonic()
    try:
        cap = adapter.max_output_tokens(spec.model)
        options = RunOptions(max_output_tokens=min(cap, max_output_tokens) if cap else max_output_tokens)
        try:
            request = adapter.build_request(
                system_prompt=SYSTEM_PROMPT,
                user_prompt=USER_PROMPT,
                model=spec.model,
                options=options,
                stream=adapter.default_stream,
            )
        except ValueError:
            # e.g. a manual thinking budget larger than the probe cap: use the model's defaults.
            request = adapter.build_request(
                system_prompt=SYSTEM_PROMPT,
                user_prompt=USER_PROMPT,
                model=spec.model,
                options=RunOptions(),
                stream=adapter.default_stream,
            )
        result = adapter.send(request, api_key=adapter.require_api_key(), stream=adapter.default_stream)
        check_served_model(adapter, spec.model, result.payload)
        text = " ".join(result.output_text.split())[:40]
        return ProbeResult(spec, True, time.monotonic() - start, repr(text) if text else "(no text)")
    except ServedModelMismatch as exc:
        return ProbeResult(spec, False, time.monotonic() - start, f"redirected: {exc}")
    except Exception as exc:  # noqa: BLE001 - report every failure mode the same way
        message = " ".join(str(exc).split())[:300]
        return ProbeResult(spec, False, time.monotonic() - start, f"{type(exc).__name__}: {message}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--model", nargs="+", help="Model ids or display names (default: all supported)")
    parser.add_argument("--provider", nargs="+", help="Only these adapters (openai, anthropic, ...)")
    parser.add_argument("--max-output-tokens", type=int, default=PROBE_MAX_OUTPUT_TOKENS)
    args = parser.parse_args()
    load_dotenv()

    specs = all_models(include_unreachable=True)
    if args.provider:
        specs = [s for s in specs if s.runner_provider in set(args.provider)]
    if args.model:
        wanted = set(args.model)
        specs = [s for s in specs if s.model in wanted or s.display_name in wanted]
    if not specs:
        raise SystemExit("No matching models.")

    print(f"Probing {len(specs)} models...")
    with ThreadPoolExecutor(max_workers=len(specs)) as pool:
        results = list(pool.map(lambda s: probe(s, args.max_output_tokens), specs))

    marks = {"ok": "ok   ", "gone": "GONE ", "error": "ERROR"}
    for r in results:
        listed = "unreachable" if r.spec.unreachable else "reachable"
        print(f"{marks[r.status]} {r.spec.model:<32} [{listed}] {r.seconds:6.1f}s  {r.detail}")

    came_back = [r for r in results if r.status == "ok" and r.spec.unreachable]
    went_away = [r for r in results if r.status == "gone" and not r.spec.unreachable]
    unknown = [r for r in results if r.status == "error"]
    for title, group in (
        ("Answered but listed in UNREACHABLE_MODELS (remove them):", came_back),
        ("Gone or redirected but not in UNREACHABLE_MODELS (add them, with the date and error):", went_away),
        ("Couldn't tell (billing, quota, or a rejected parameter; see the error):", unknown),
    ):
        if group:
            print(f"\n{title}")
            for r in group:
                print(f"- {r.spec.provider}/{r.spec.model}")
    if not (came_back or went_away or unknown):
        print("\nAll results match UNREACHABLE_MODELS.")


if __name__ == "__main__":
    main()
