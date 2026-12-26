"""Run one puzzle against one model and record the request and response."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable
from uuid import uuid4

from src.costs import CostBreakdown, TokenBreakdown, format_cost_line
from src.models import adapter_for
from src.providers.base import (
    PartialResponse,
    RunOptions,
    SendResult,
    check_finished,
    check_served_model,
    is_finished,
)
from src.puzzles import load_puzzle
from src.rate_limits import paced, sent_at
from src.storage import ResponseStore, normalize_special_settings, utc_now_iso
from src.system_prompt import load_system_prompt

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RESPONSES_DIR = REPO_ROOT / "responses"


@dataclass(frozen=True)
class RunResult:
    run_id: str
    request_payload: dict[str, Any]
    response_payload: dict[str, Any] | None
    output_text: str
    request_path: Path | None
    response_path: Path | None
    sse_event_path: Path | None
    cost: CostBreakdown | None = None
    tokens: TokenBreakdown | None = None


def run_puzzle(
    *,
    puzzle_name: str,
    model: str,
    provider: str | None = None,
    max_output_tokens: int | None = None,
    temperature: float | None = None,
    top_p: float | None = None,
    top_k: int | None = None,
    reasoning: Any = None,
    output_config: dict[str, Any] | None = None,
    seed: int | None = None,
    stream: bool | None = None,
    special_settings: str | None = None,
    dry_run: bool = False,
    debug_sse: bool = False,
    debug_sse_path: Path | None = None,
    run_id: str | None = None,
    puzzle_dir: Path | None = None,
    system_path: Path | None = None,
    responses_dir: Path | None = None,
    api_key: str | None = None,
    quiet: bool = False,
    on_first_data: Callable[[], None] | None = None,
    on_send: Callable[[float], None] | None = None,
) -> RunResult:
    """Run `puzzle_name` on `model`, appending request/response records to storage.

    Defaults come from the model (highest reasoning, max output length, streaming per
    provider). `provider` forces an adapter (openai, anthropic, gemini, xai, fireworks).
    `reasoning` is provider-specific; see RunOptions. `dry_run` records the request only;
    `debug_sse` dumps raw stream events under tmp/ and records nothing.
    Requests hold one of the model's rate-limit slots while in flight (src/rate_limits.py);
    `on_send` is called with the seconds spent waiting for it, right before sending.
    """
    adapter = adapter_for(model, provider)
    options = RunOptions(
        max_output_tokens=max_output_tokens,
        temperature=temperature,
        top_p=top_p,
        top_k=top_k,
        reasoning=reasoning,
        output_config=output_config,
        seed=seed,
    )
    stream = adapter.default_stream if stream is None else stream
    if debug_sse and not stream:
        raise ValueError("debug_sse requires streaming")

    system_prompt = load_system_prompt(
        system_path, model=model, max_output_tokens=max_output_tokens
    )
    puzzle = load_puzzle(puzzle_name, puzzle_dir)
    created_at = utc_now_iso()
    run_id = run_id or uuid4().hex
    storage_provider, storage_model = adapter.storage(model)
    settings_label = (
        normalize_special_settings(special_settings)
        if special_settings and special_settings.strip()
        else normalize_special_settings(adapter.special_settings(options, model))
    )

    request_payload = adapter.build_request(
        system_prompt=system_prompt.text,
        user_prompt=puzzle.text,
        model=model,
        options=options,
        stream=stream,
    )
    record_meta = dict(
        run_id=run_id,
        created_at=created_at,
        provider=storage_provider,
        model=storage_model,
        puzzle_id=puzzle.id,
        puzzle_name=puzzle.name,
        puzzle_version=puzzle.version,
        special_settings=settings_label,
    )

    store: ResponseStore | None = None
    request_path: Path | None = None
    if not debug_sse:
        store = ResponseStore(responses_dir or DEFAULT_RESPONSES_DIR)
        request_path = store.record_request(**record_meta, request_payload=request_payload)

    if dry_run:
        return RunResult(
            run_id=run_id,
            request_payload=request_payload,
            response_payload=None,
            output_text="",
            request_path=request_path,
            response_path=None,
            sse_event_path=None,
        )

    max_tokens = adapter.request_max_tokens(request_payload)
    if not quiet:
        print(f"Requesting {model} for puzzle '{puzzle.name}' (v{puzzle.version})", flush=True)
        if not stream:
            print("Streaming is off for this provider; the output arrives all at once.", flush=True)
    progress = _progress_printer(max_tokens, quiet=quiet, on_first_data=on_first_data)

    sse_event_path = None
    if debug_sse:
        sse_event_path = debug_sse_path or (
            REPO_ROOT
            / "tmp"
            / f"{adapter.name}-sse-{storage_model}-{run_id}-{_filename_timestamp(created_at)}.jsonl"
        )
        if not quiet:
            print(f"DEBUG MODE: skips storage; writing stream events to {sse_event_path}")

    with paced(adapter, model, request_payload) as waited:
        if waited >= 1 and not quiet:
            print(f"Waited {waited:.0f}s for a slot under the rate limit.", flush=True)
        if on_send is not None:
            on_send(waited)
        interrupted: PartialResponse | None = None
        try:
            sent = adapter.send(
                request_payload,
                api_key=api_key or adapter.require_api_key(),
                stream=stream,
                progress=progress if stream else None,
                sse_event_path=sse_event_path,
            )
        except PartialResponse as exc:  # store what arrived, then fail below
            interrupted = exc
            sent = SendResult(payload=exc.payload, output_text=adapter.output_text(exc.payload))
    if not quiet and stream and max_tokens is not None:
        print("", flush=True)
    request_completed_at = utc_now_iso()
    check_served_model(adapter, model, sent.payload)

    payload = sent.payload if isinstance(sent.payload, dict) else None
    tokens = adapter.usage(payload) if payload is not None else None
    cost = adapter.cost(payload, model) if payload is not None else None

    derived: dict[str, Any] = {
        "timing": {
            "request_started_at": sent_at(),  # after any wait for a rate limit, unlike created_at
            "request_completed_at": request_completed_at,
        },
        "completed": interrupted is None and is_finished(adapter, sent.payload),
    }
    if interrupted is not None:
        derived["error"] = str(interrupted)
    price_schedule = adapter.price_schedule(model)
    if price_schedule is not None:
        derived["price_schedule"] = price_schedule
    derived["model_alias"] = adapter.display_model(model)
    if payload is not None:
        derived["served_by"] = adapter.served_by(model, payload)
    derived.update(adapter.derived_extras(model, request_payload))

    response_path = None
    if store is not None:
        response_path = store.record_response(
            **record_meta,
            request_payload=request_payload,
            response_payload=sent.payload,
            derived=derived,
        )
    if interrupted is not None:
        raise interrupted
    check_finished(adapter, model, sent.payload)

    if not quiet and payload is not None:
        supports_reasoning = adapter.supports_reasoning(model)
        _print_summary(
            payload=payload,
            tokens=tokens,
            cost=cost,
            max_output_tokens=max_tokens,
            supports_reasoning=supports_reasoning,
            reasoning_disabled=adapter.reasoning_disabled(options, model),
            combine_reasoning_output=(
                supports_reasoning
                and tokens is not None
                and tokens.reasoning_tokens is None
                and not adapter.reports_reasoning_tokens(model)
            ),
        )
        if response_path is not None:
            print(
                f"Saved to {_relative(response_path)}. "
                f"Read it with: python -m scripts.print_response {storage_model} {puzzle.name}",
                flush=True,
            )

    return RunResult(
        run_id=run_id,
        request_payload=request_payload,
        response_payload=sent.payload,
        output_text=sent.output_text,
        request_path=request_path,
        response_path=response_path,
        sse_event_path=sse_event_path,
        cost=cost,
        tokens=tokens,
    )


def _filename_timestamp(created_at: str) -> str:
    return datetime.fromisoformat(created_at).astimezone(timezone.utc).strftime("%Y-%m-%dT%H%M%SZ")


def _relative(path: Path) -> str:
    try:
        return str(path.relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def _progress_printer(
    max_tokens: int | None,
    *,
    quiet: bool,
    on_first_data: Callable[[], None] | None,
) -> Callable[[int], None]:
    """Callback for cumulative streamed chars; prints an approximate token count."""
    width = len(str(max_tokens)) if max_tokens is not None else 0
    state = {"chars": 0, "fired": False}

    def progress(chars: int) -> None:
        if on_first_data is not None and not state["fired"] and chars > 0:
            state["fired"] = True
            on_first_data()
        if quiet or width == 0 or chars == state["chars"]:
            return
        state["chars"] = chars
        # Only characters are visible mid-stream; ~4 chars per token.
        approx = str(int(chars / 4)).zfill(width)
        print(f"\rReceiving output text, ≈ {approx} / {max_tokens} tokens", end="", flush=True)

    return progress


def _print_summary(
    *,
    payload: dict[str, Any],
    tokens: TokenBreakdown | None,
    cost: CostBreakdown | None,
    max_output_tokens: int | None,
    supports_reasoning: bool,
    reasoning_disabled: bool,
    combine_reasoning_output: bool,
) -> None:
    if payload.get("error") is None:
        print("Received complete response with no errors.", flush=True)
    if tokens is not None:
        line = _token_line(
            tokens,
            max_output_tokens=max_output_tokens,
            supports_reasoning=supports_reasoning,
            reasoning_disabled=reasoning_disabled,
            combine_reasoning_output=combine_reasoning_output,
        )
        if line:
            print(line, flush=True)
    if cost is not None:
        if not supports_reasoning:
            print(format_cost_line(cost, include_reasoning=False), flush=True)
        elif combine_reasoning_output:
            print(
                format_cost_line(cost, include_reasoning=False, output_label="reasoning+output"),
                flush=True,
            )
        else:
            print(format_cost_line(cost), flush=True)


def _token_line(
    tokens: TokenBreakdown,
    *,
    max_output_tokens: int | None,
    supports_reasoning: bool,
    reasoning_disabled: bool,
    combine_reasoning_output: bool,
) -> str | None:
    if tokens.input_tokens is None and tokens.reasoning_tokens is None and tokens.output_tokens is None:
        return None

    def label(value: int | None) -> str:
        return str(value) if isinstance(value, int) else "unknown"

    if not supports_reasoning:
        line = f"Actual tokens: input={label(tokens.input_tokens)}, output={label(tokens.output_tokens)}"
    elif combine_reasoning_output:
        line = (
            f"Actual tokens: input={label(tokens.input_tokens)}, "
            f"reasoning+output={label(tokens.output_tokens)}"
        )
    else:
        thinking = "0 (disabled)" if reasoning_disabled else label(tokens.reasoning_tokens)
        line = (
            f"Actual tokens: input={label(tokens.input_tokens)}, "
            f"thinking={thinking}, output={label(tokens.output_tokens)}"
        )
    if isinstance(tokens.output_tokens, int) and max_output_tokens:
        percent = int(round(tokens.output_tokens / max_output_tokens * 100))
        line = f"{line} ({percent}% of allowable output)"
    return line
