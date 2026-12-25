"""Anthropic Messages API adapter."""

from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path
from typing import Any, Callable, Iterator
import urllib.error
import urllib.request

from src.costs import CostBreakdown, TokenBreakdown, compute_cost_breakdown
from src.providers.base import (
    READ_TIMEOUT_S,
    ProviderAdapter,
    RunOptions,
    SendResult,
    text_from_blocks,
    raise_with_partial,
)


DEFAULT_BASE_URL = "https://api.anthropic.com/v1/messages"
DEFAULT_VERSION = "2023-06-01"

MODEL_DEFAULTS: dict[str, dict[str, int | None]] = {
    "claude-haiku-5-5": {"max_output_tokens": 128000},
    "claude-sonnet-5-5": {"max_output_tokens": 128000},
    "claude-opus-5-5": {"max_output_tokens": 128000},
    "claude-opus-5": {"max_output_tokens": 128000},
    "claude-sonnet-5": {"max_output_tokens": 128000},
    "claude-opus-4-8": {"max_output_tokens": 128000},
    "claude-haiku-4-5-20251001": {"max_output_tokens": 64000, "thinking_budget_tokens": 20000},
    "claude-opus-5-6": {"max_output_tokens": 128000},
    "claude-sonnet-5-6": {"max_output_tokens": 128000},
    "claude-fable-5-2": {"max_output_tokens": 128000},
    "claude-fable-5-1": {"max_output_tokens": 128000},
    "claude-fable-5": {"max_output_tokens": 128000},
    "claude-opus-4-7": {"max_output_tokens": 128000},
    "claude-opus-4-6": {"max_output_tokens": 128000},
    "claude-sonnet-4-6": {"max_output_tokens": 128000},  # 64k until 2026-12-10; docs now say 128k
    "claude-opus-4-5-20251101": {"max_output_tokens": 64000, "thinking_budget_tokens": 20000},
    "claude-opus-4-20250514": {"max_output_tokens": 32000, "thinking_budget_tokens": 20000},
    "claude-3-haiku-20240307": {"max_output_tokens": 4000},
}

SUPPORTED_MODELS: set[str] = set(MODEL_DEFAULTS.keys())

MODEL_ALIASES: dict[str, str] = {
    "claude-haiku-5-5": "Claude Haiku 5.5",
    "claude-sonnet-5-5": "Claude Sonnet 5.5",
    "claude-opus-5-5": "Claude Opus 5.5",
    "claude-opus-5": "Claude Opus 5",
    "claude-sonnet-5": "Claude Sonnet 5",
    "claude-opus-4-8": "Claude Opus 4.8",
    "claude-haiku-4-5-20251001": "Claude Haiku 4.5",
    "claude-opus-5-6": "Claude Opus 5.6",
    "claude-sonnet-5-6": "Claude Sonnet 5.6",
    "claude-fable-5-2": "Claude Fable 5.2",
    "claude-fable-5-1": "Claude Fable 5.1",
    "claude-fable-5": "Claude Fable 5",
    "claude-opus-4-7": "Claude Opus 4.7",
    "claude-opus-4-6": "Claude Opus 4.6",
    "claude-sonnet-4-6": "Claude Sonnet 4.6",
    "claude-opus-4-5-20251101": "Claude Opus 4.5",
    "claude-opus-4-20250514": "Opus 4",
    "claude-3-haiku-20240307": "Claude Haiku 3",
}

PROVIDER_ALIASES: dict[str, str] = {
    "anthropic": "Anthropic",
}

# Thinking is always on and adaptive is the only mode
ALWAYS_ADAPTIVE_MODELS: set[str] = {
    "claude-sonnet-5-5",
    "claude-opus-5-5",
    "claude-opus-5-6",
    "claude-sonnet-5-6",
    "claude-fable-5-2",
    "claude-fable-5-1",
    "claude-fable-5",
}
# Adaptive thinking that can also be turned off (we never do); they too omit thinking text unless asked to summarize it
OPTIONAL_ADAPTIVE_MODELS: set[str] = {"claude-haiku-5-5", "claude-opus-5", "claude-sonnet-5", "claude-opus-4-8", "claude-opus-4-7"}
ADAPTIVE_THINKING_MODELS: set[str] = ALWAYS_ADAPTIVE_MODELS | OPTIONAL_ADAPTIVE_MODELS | {"claude-opus-4-6", "claude-sonnet-4-6"}
MANUAL_THINKING_MODELS: set[str] = {"claude-haiku-4-5-20251001", "claude-opus-4-5-20251101", "claude-opus-4-20250514"}
REASONING_MODELS: set[str] = ADAPTIVE_THINKING_MODELS | MANUAL_THINKING_MODELS
MAX_EFFORT_OUTPUT_MODELS: set[str] = ADAPTIVE_THINKING_MODELS
# Models that default to omitted thinking display and require explicit "summarized", expect this to be true for Claude 4.7+
SUMMARIZED_DISPLAY_REQUIRED_MODELS: set[str] = ALWAYS_ADAPTIVE_MODELS | OPTIONAL_ADAPTIVE_MODELS

PRICE_SCHEDULES_USD_PER_MILLION: dict[str, dict[str, float | None]] = {
    "claude-haiku-5-5": {"input": 0.1, "output": 0.5},  # prompts up to 100,000 tokens; 0.50 / 2.50 above
    "claude-sonnet-5-5": {"input": 2.0, "output": 10.0},
    "claude-opus-5-5": {"input": 4.0, "output": 20.0},
    "claude-opus-5": {"input": 5.0, "output": 25.0},
    "claude-sonnet-5": {"input": 2.0, "output": 10.0},
    "claude-opus-4-8": {"input": 5.0, "output": 25.0},
    "claude-haiku-4-5-20251001": {"input": 1.0, "output": 5.0},
    "claude-opus-5-6": {"input": 4.0, "output": 20.0},
    "claude-sonnet-5-6": {"input": 2.0, "output": 10.0},
    "claude-fable-5-2": {"input": 8.0, "output": 40.0},
    "claude-fable-5-1": {"input": 10.0, "output": 50.0},
    "claude-fable-5": {"input": 10.0, "output": 50.0},
    "claude-opus-4-7": {"input": 5.0, "output": 25.0},
    "claude-opus-4-6": {"input": 5.0, "output": 25.0},
    "claude-sonnet-4-6": {"input": 3.0, "output": 15.0},
    "claude-opus-4-5-20251101": {"input": 5.0, "output": 25.0},
    "claude-opus-4-20250514": {"input": 15.0, "output": 75.0},
    "claude-3-haiku-20240307": {"input": 0.25, "output": 1.25},
}

MODEL_RELEASE_DATES: dict[str, str] = {
    "claude-haiku-5-5": "2026-10-07",
    "claude-sonnet-5-5": "2026-09-28",
    "claude-opus-5-5": "2026-09-22",
    "claude-opus-5": "2026-07-24",
    "claude-sonnet-5": "2026-06-30",
    "claude-opus-4-8": "2026-05-28",
    "claude-haiku-4-5-20251001": "2025-10-15",
    "claude-opus-5-6": "2026-12-21",
    "claude-sonnet-5-6": "2026-12-21",
    "claude-fable-5-2": "2026-11-09",
    "claude-fable-5-1": "2026-09-01",
    "claude-fable-5": "2026-06-09",
    "claude-opus-4-7": "2026-04-16",
    "claude-opus-4-6": "2026-02-05",
    "claude-sonnet-4-6": "2026-02-17",
    "claude-opus-4-5-20251101": "2025-11-24",
    "claude-opus-4-20250514": "2025-05-22",
    "claude-3-haiku-20240307": "2024-03-13",
}

# Retirement dates (source: GET /v1/models -> retires_at, cross-checked against
# platform.claude.com/docs/en/about-claude/model-deprecations). Used by --model RETIRING.
MODEL_SHUTDOWN_DATES: dict[str, str] = {
    "claude-opus-4-5-20251101": "2027-01-22",  # deprecated 2026-11-23
    "claude-opus-4-20250514": "2026-06-15",
    "claude-3-haiku-20240307": "2026-04-20",
}


@dataclass(frozen=True)
class AnthropicResponse:
    payload: dict[str, Any]
    output_text: str


def require_api_key(env_var: str = "ANTHROPIC_API_KEY") -> str:
    api_key = os.getenv(env_var)
    if not api_key:
        raise EnvironmentError(f"Missing {env_var} for Anthropic API access")
    return api_key


def price_schedule_for_model(model: str) -> dict[str, Any] | None:
    schedule = PRICE_SCHEDULES_USD_PER_MILLION.get(model)
    if schedule is None:
        return None
    return {
        "currency": "usd",
        "unit": "per_million_tokens",
        "input": schedule["input"],
        "output": schedule["output"],
    }


def display_model_name(model: str) -> str:
    return MODEL_ALIASES.get(model, model)


def display_provider_name(provider: str) -> str:
    return PROVIDER_ALIASES.get(provider, provider)


def supports_reasoning(model: str) -> bool:
    return model in REASONING_MODELS


def supports_model(model: str) -> bool:
    return model in SUPPORTED_MODELS


def default_thinking_budget_for_model(model: str) -> int | None:
    defaults = MODEL_DEFAULTS.get(model, {})
    return defaults.get("thinking_budget_tokens")


def default_thinking_config_for_model(model: str) -> dict[str, Any] | None:
    if model in ADAPTIVE_THINKING_MODELS:
        config: dict[str, Any] = {"type": "adaptive"}
        if model in SUMMARIZED_DISPLAY_REQUIRED_MODELS:
            config["display"] = "summarized"
        return config
    if model in MANUAL_THINKING_MODELS:
        budget_tokens = default_thinking_budget_for_model(model)
        if budget_tokens is None:
            return None
        return {"type": "enabled", "budget_tokens": budget_tokens}
    return None


def default_output_config_for_model(model: str) -> dict[str, Any] | None:
    if model in MAX_EFFORT_OUTPUT_MODELS:
        return {"effort": "max"}
    return None


def extract_usage_breakdown(payload: dict[str, Any]) -> TokenBreakdown | None:
    usage = payload.get("usage")
    if not isinstance(usage, dict):
        return None
    input_tokens = usage.get("input_tokens")
    cache_creation_tokens = usage.get("cache_creation_input_tokens")
    cache_read_tokens = usage.get("cache_read_input_tokens")
    output_tokens = usage.get("output_tokens")
    details = usage.get("output_tokens_details")  # reported since late 2026; part of output_tokens
    thinking_tokens = details.get("thinking_tokens") if isinstance(details, dict) else None
    input_total = None
    if isinstance(input_tokens, int):
        input_total = input_tokens
        if isinstance(cache_creation_tokens, int):
            input_total += cache_creation_tokens
        if isinstance(cache_read_tokens, int):
            input_total += cache_read_tokens
    return TokenBreakdown(
        input_tokens=input_total,
        reasoning_tokens=thinking_tokens if isinstance(thinking_tokens, int) else None,
        output_tokens=output_tokens if isinstance(output_tokens, int) else None,
    )


def calculate_cost_breakdown(payload: dict[str, Any], *, model: str) -> CostBreakdown | None:
    schedule = price_schedule_for_model(model)
    if schedule is None:
        return None
    tokens = extract_usage_breakdown(payload)
    if tokens is None:
        return None
    return compute_cost_breakdown(tokens, schedule, output_includes_reasoning=True)


def _system_blocks(system_prompt: str) -> list[dict[str, str]]:
    return [{"type": "text", "text": system_prompt}]


def build_messages_request(
    *,
    system_prompt: str,
    user_prompt: str,
    model: str,
    max_output_tokens: int | None,
    temperature: float | None = None,
    top_p: float | None = None,
    top_k: int | None = None,
    thinking: dict[str, Any] | None = None,
    output_config: dict[str, Any] | None = None,
    stream: bool | None = None,
) -> dict[str, Any]:
    if max_output_tokens is None:
        defaults = MODEL_DEFAULTS.get(model, {})
        max_output_tokens = defaults.get("max_output_tokens")
    if max_output_tokens is None:
        raise ValueError("max_output_tokens must be set for Anthropic requests")
    if thinking is not None and (temperature is not None or top_k is not None):
        raise ValueError("Anthropic thinking is incompatible with temperature or top_k")
    if thinking is not None:
        thinking_type = thinking.get("type")
        if thinking_type == "adaptive":
            if model not in ADAPTIVE_THINKING_MODELS:
                raise ValueError("Anthropic thinking.type 'adaptive' is not supported")
            budget_tokens = thinking.get("budget_tokens")
            if budget_tokens is not None:
                raise ValueError("Anthropic adaptive thinking forbids budget_tokens")
            effort = thinking.get("effort")
            if effort is not None and not isinstance(effort, str):
                raise ValueError("Anthropic adaptive thinking.effort must be a string")
        elif thinking_type == "enabled":
            if model in ADAPTIVE_THINKING_MODELS:
                raise ValueError("Anthropic thinking.type must be 'adaptive' for this model")
            budget_tokens = thinking.get("budget_tokens")
            if not isinstance(budget_tokens, int):
                raise ValueError("Anthropic thinking.budget_tokens must be an integer")
            if budget_tokens <= 0:
                raise ValueError("Anthropic thinking.budget_tokens must be positive")
            if budget_tokens >= max_output_tokens:
                raise ValueError(
                    "Anthropic thinking.budget_tokens must be less than max_tokens"
                )
        else:
            raise ValueError(
                "Anthropic thinking.type must be 'enabled' or 'adaptive' when provided"
            )
    if output_config is not None:
        effort = output_config.get("effort")
        if effort is not None and not isinstance(effort, str):
            raise ValueError("Anthropic output_config.effort must be a string")

    payload: dict[str, Any] = {
        "model": model,
        "max_tokens": max_output_tokens,
        "system": _system_blocks(system_prompt),
        "messages": [{"role": "user", "content": user_prompt}],
    }
    if temperature is not None:
        payload["temperature"] = temperature
    if top_p is not None:
        payload["top_p"] = top_p
    if top_k is not None:
        payload["top_k"] = top_k
    if thinking is not None:
        payload["thinking"] = thinking
    if output_config is not None:
        payload["output_config"] = output_config
    if stream is not None:
        payload["stream"] = stream
    return payload


def _iter_sse_events(response: Any) -> Iterator[dict[str, Any]]:
    event_type: str | None = None
    data_lines: list[str] = []
    while True:
        line_bytes = response.readline()
        if not line_bytes:
            if data_lines:
                yield _parse_sse_event(event_type, data_lines)
            break
        line = line_bytes.decode("utf-8", errors="replace").rstrip("\r\n")
        if not line:
            if data_lines:
                yield _parse_sse_event(event_type, data_lines)
            event_type = None
            data_lines = []
            continue
        if line.startswith(":"):
            continue
        if line.startswith("event:"):
            event_type = line[len("event:"):].strip() or None
            continue
        if line.startswith("data:"):
            data_lines.append(line[len("data:"):].lstrip())
    return


def _parse_sse_event(event_type: str | None, data_lines: list[str]) -> dict[str, Any]:
    data = "\n".join(data_lines)
    if data == "[DONE]":
        return {"event": event_type, "data": {"type": "done"}}
    try:
        parsed = json.loads(data)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Failed to parse Anthropic stream event: {data}") from exc
    if not isinstance(parsed, dict):
        raise RuntimeError(f"Unexpected Anthropic stream event payload: {parsed}")
    return {"event": event_type, "data": parsed}


def _extract_text_blocks(payload: dict[str, Any]) -> list[str]:
    content = payload.get("content")
    if not isinstance(content, list):
        return []
    chunks: list[str] = []
    for block in content:
        if not isinstance(block, dict):
            continue
        if block.get("type") != "text":
            continue
        text = block.get("text")
        if isinstance(text, str):
            chunks.append(text)
    return chunks


def _extract_thinking_blocks(payload: dict[str, Any]) -> list[str]:
    content = payload.get("content")
    if not isinstance(content, list):
        return []
    chunks: list[str] = []
    for block in content:
        if not isinstance(block, dict):
            continue
        if block.get("type") != "thinking":
            continue
        thinking = block.get("thinking")
        if isinstance(thinking, str):
            chunks.append(thinking)
    return chunks


def extract_output_text(payload: dict[str, Any]) -> str:
    chunks = _extract_text_blocks(payload)
    return "".join(chunks)


def extract_thinking_text(payload: dict[str, Any]) -> str:
    chunks = _extract_thinking_blocks(payload)
    return "\n\n\n".join(chunks)


def _update_content_block(block: dict[str, Any], delta: dict[str, Any]) -> None:
    delta_type = delta.get("type")
    if delta_type == "text_delta":
        text = delta.get("text")
        if isinstance(text, str):
            existing = block.get("text")
            block["text"] = f"{existing}{text}" if isinstance(existing, str) else text
    elif delta_type == "thinking_delta":
        thinking = delta.get("thinking")
        if isinstance(thinking, str):
            existing = block.get("thinking")
            block["thinking"] = (
                f"{existing}{thinking}" if isinstance(existing, str) else thinking
            )
    elif delta_type == "signature_delta":
        signature = delta.get("signature")
        if isinstance(signature, str):
            block["signature"] = signature
    elif delta_type == "input_json_delta":
        partial = delta.get("partial_json")
        if isinstance(partial, str):
            existing = block.get("partial_json")
            block["partial_json"] = (
                f"{existing}{partial}" if isinstance(existing, str) else partial
            )


def _reconstruct_stream_payload(events: list[dict[str, Any]]) -> dict[str, Any]:
    response_payload: dict[str, Any] = {}
    content_blocks: dict[int, dict[str, Any]] = {}

    for event in events:
        data_payload = event.get("data")
        if not isinstance(data_payload, dict):
            continue
        event_type = event.get("event") or data_payload.get("type")
        if event_type == "message_start":
            message = data_payload.get("message")
            if isinstance(message, dict):
                response_payload = dict(message)
        elif event_type == "content_block_start":
            index = data_payload.get("index")
            block = data_payload.get("content_block")
            if isinstance(index, int) and isinstance(block, dict):
                content_blocks[index] = dict(block)
        elif event_type == "content_block_delta":
            index = data_payload.get("index")
            delta = data_payload.get("delta")
            if not isinstance(index, int) or not isinstance(delta, dict):
                continue
            block = content_blocks.setdefault(index, {"type": delta.get("type")})
            _update_content_block(block, delta)
        elif event_type == "message_delta":
            delta = data_payload.get("delta")
            if isinstance(delta, dict):
                # stop_reason, stop_sequence, and stop_details (a refusal's category and explanation), plus
                # anything Anthropic adds later: all are top-level message fields.
                response_payload.update(delta)
            usage = data_payload.get("usage")
            if isinstance(usage, dict):
                response_payload["usage"] = usage

    if content_blocks:
        response_payload["content"] = [
            content_blocks[index] for index in sorted(content_blocks.keys())
        ]
    return response_payload


def send_messages_request(
    payload: dict[str, Any],
    *,
    api_key: str,
    base_url: str = DEFAULT_BASE_URL,
    api_version: str = DEFAULT_VERSION,
    timeout_s: float = READ_TIMEOUT_S,
    progress_callback: Callable[[int], None] | None = None,
    sse_event_path: Path | None = None,
) -> AnthropicResponse:
    data = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        base_url,
        data=data,
        method="POST",
        headers={
            "x-api-key": api_key,
            "anthropic-version": api_version,
            "content-type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout_s) as response:
            if payload.get("stream") is True:
                events: list[dict[str, Any]] = []
                streamed_chars = 0
                sse_handle = None
                if sse_event_path is not None:
                    sse_event_path.parent.mkdir(parents=True, exist_ok=True)
                    sse_handle = sse_event_path.open("a", encoding="utf-8")
                try:
                    for event in _iter_sse_events(response):
                        events.append(event)
                        if sse_handle is not None:
                            sse_handle.write(json.dumps(event, ensure_ascii=True))
                            sse_handle.write("\n")
                        if event["data"].get("type") == "error":
                            raise RuntimeError(f"Anthropic API error mid-stream: {json.dumps(event['data'].get('error'))}")
                        if progress_callback is None:
                            continue
                        data_payload = event.get("data")
                        if not isinstance(data_payload, dict):
                            continue
                        event_type = event.get("event") or data_payload.get("type")
                        if event_type != "content_block_delta":
                            continue
                        delta = data_payload.get("delta")
                        if not isinstance(delta, dict):
                            continue
                        if delta.get("type") != "text_delta":
                            continue
                        text = delta.get("text")
                        if isinstance(text, str):
                            streamed_chars += len(text)
                            progress_callback(streamed_chars)
                except Exception as exc:
                    raise_with_partial(exc, _reconstruct_stream_payload(events) if events else None)
                finally:
                    if sse_handle is not None:
                        sse_handle.close()
                response_payload = _reconstruct_stream_payload(events)
                output_text = extract_output_text(response_payload)
                if progress_callback is not None and output_text:
                    progress_callback(len(output_text))
                return AnthropicResponse(payload=response_payload, output_text=output_text)
            body = response.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        error_body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Anthropic API error {exc.code}: {error_body}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Anthropic API connection error: {exc}") from exc
    payload = json.loads(body)
    output_text = extract_output_text(payload) if isinstance(payload, dict) else ""
    return AnthropicResponse(payload=payload, output_text=output_text)


class AnthropicAdapter(ProviderAdapter):
    name = "anthropic"

    def models(self) -> list[str]:
        return sorted(SUPPORTED_MODELS)

    def supports(self, model: str) -> bool:
        return model in SUPPORTED_MODELS

    def display_model(self, model: str) -> str:
        return display_model_name(model)

    def display_provider(self, storage_provider: str) -> str:
        return display_provider_name(storage_provider)

    def release_date(self, model: str) -> str | None:
        return MODEL_RELEASE_DATES.get(model)

    def shutdown_date(self, model: str) -> str | None:
        return MODEL_SHUTDOWN_DATES.get(model)

    def max_output_tokens(self, model: str) -> int | None:
        return MODEL_DEFAULTS.get(model, {}).get("max_output_tokens")

    def supports_reasoning(self, model: str) -> bool:
        return supports_reasoning(model)

    def require_api_key(self) -> str:
        return require_api_key()

    def build_request(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        model: str,
        options: RunOptions,
        stream: bool,
    ) -> dict[str, Any]:
        thinking = options.reasoning
        if thinking is None and supports_reasoning(model):
            thinking = default_thinking_config_for_model(model)
        output_config = options.output_config
        if output_config is None:
            output_config = default_output_config_for_model(model)
        return build_messages_request(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            model=model,
            max_output_tokens=options.max_output_tokens,
            temperature=options.temperature,
            top_p=options.top_p,
            top_k=options.top_k,
            thinking=thinking,
            output_config=output_config,
            stream=stream,
        )

    def send(
        self,
        request: dict[str, Any],
        *,
        api_key: str,
        stream: bool,
        progress: Callable[[int], None] | None = None,
        sse_event_path: Path | None = None,
    ) -> SendResult:
        response = send_messages_request(
            request,
            api_key=api_key,
            progress_callback=progress if stream else None,
            sse_event_path=sse_event_path,
        )
        text = response.output_text
        if not text and isinstance(response.payload, dict):
            text = extract_output_text(response.payload)
        return SendResult(payload=response.payload, output_text=text)

    def input_text(self, request: dict[str, Any]) -> tuple[str, str]:
        system_text = text_from_blocks(request.get("system", []))
        user_text = ""
        for message in request.get("messages") or []:
            if isinstance(message, dict) and message.get("role") == "user":
                user_text = text_from_blocks(message.get("content"))
                break
        return system_text, user_text

    def output_text(self, payload: dict[str, Any]) -> str:
        return extract_output_text(payload)

    def thinking_blocks(self, payload: dict[str, Any]) -> list[str]:
        return _extract_thinking_blocks(payload)

    def thinking_is_summary(self, payload: dict[str, Any]) -> bool:
        return True  # every archived Claude that thinks is Claude 4 or later, which returns summaries

    def reasoned(self, payload: dict[str, Any]) -> bool:
        # A thinking block can be empty (Opus 4.7's default display is "omitted")
        return any(block.get("type") == "thinking" for block in payload.get("content") or [])

    def finish_reason(self, payload: dict[str, Any]) -> str | None:
        return payload.get("stop_reason")

    def usage(self, payload: dict[str, Any]) -> TokenBreakdown | None:
        return extract_usage_breakdown(payload)

    def cost(self, payload: dict[str, Any], model: str) -> CostBreakdown | None:
        return calculate_cost_breakdown(payload, model=model)

    def price_schedule(self, model: str) -> dict[str, Any] | None:
        return price_schedule_for_model(model)

    def reports_reasoning_tokens(self, model: str) -> bool:
        # Anthropic bills thinking as output tokens; only recent responses report it separately.
        return False


ADAPTER = AnthropicAdapter()
