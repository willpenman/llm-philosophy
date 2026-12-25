"""Gemini API adapter via the google-genai SDK."""

from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path
from typing import Any, Callable
import warnings

from src.costs import CostBreakdown, TokenBreakdown, compute_cost_breakdown
from src.providers.base import (
    KEEPALIVE_SOCKET_OPTIONS,
    ProviderAdapter,
    RunOptions,
    SendResult,
    text_from_blocks,
    raise_with_partial,
    split_summary,
)


MODEL_ALIASES: dict[str, str] = {
    "gemini-helium": "Gemini Helium",
    "gemini-3.6-flash": "Gemini 3.6 Flash",
    "gemini-3.5-flash-lite": "Gemini 3.5 Flash-Lite",
    "gemma-4-31b-it": "Gemma 4 31B",
    "gemma-4-26b-a4b-it": "Gemma 4 26B A4B",
    "gemini-3.1-flash-lite": "Gemini 3.1 Flash-Lite",
    "gemini-3-flash-preview": "Gemini 3 Flash Preview",
    "gemini-2.0-flash-lite-001": "Gemini 2.0 Flash Lite",
    "gemini-2.5-pro": "Gemini 2.5 Pro",
    "gemini-3-pro-preview": "Gemini 3 Pro Preview",
    "gemini-3.1-pro-preview": "Gemini 3.1 Pro",
    "gemini-3.8-flash": "Gemini 3.8 Flash",
    "gemini-4-carbon": "Gemini 4 Carbon",
    "gemini-4-hydrogen": "Gemini 4 Hydrogen",
    "gemini-4-neon": "Gemini 4 Neon",
}

SUPPORTED_MODELS: set[str] = {
    "gemini-helium",
    "gemini-3.6-flash",
    "gemini-3.5-flash-lite",
    "gemma-4-31b-it",
    "gemma-4-26b-a4b-it",
    "gemini-3.1-flash-lite",
    "gemini-3-flash-preview",
    "gemini-2.0-flash-lite-001",
    "gemini-2.5-pro",
    "gemini-3-pro-preview",
    "gemini-3.1-pro-preview",
    "gemini-3.8-flash",
    "gemini-4-carbon",
    "gemini-4-hydrogen",
    "gemini-4-neon",
}

MODEL_DEFAULTS: dict[str, dict[str, int | None]] = {
    "gemini-helium": {"max_output_tokens": 65536},
    "gemini-3.6-flash": {"max_output_tokens": 65536},
    "gemini-3.5-flash-lite": {"max_output_tokens": 65536},
    "gemma-4-31b-it": {"max_output_tokens": 32768},
    "gemma-4-26b-a4b-it": {"max_output_tokens": 32768},
    "gemini-3.1-flash-lite": {"max_output_tokens": 65536},
    "gemini-3-flash-preview": {"max_output_tokens": 65536},
    "gemini-2.0-flash-lite-001": {"max_output_tokens": 8192},
    "gemini-2.5-pro": {"max_output_tokens": 65536},
    "gemini-3-pro-preview": {"max_output_tokens": 65536},
    "gemini-3.1-pro-preview": {"max_output_tokens": 65536},
    # Gemini 4 / 3.8 Flash: 65,536 is the synchronous cap; more needs Google's background "long decode".
    "gemini-3.8-flash": {"max_output_tokens": 65536},
    "gemini-4-carbon": {"max_output_tokens": 65536},
    "gemini-4-hydrogen": {"max_output_tokens": 65536},
    "gemini-4-neon": {"max_output_tokens": 65536},
}

MODEL_DEFAULT_TEMPERATURES: dict[str, float] = {
    "gemini-3-pro-preview": 1.0,
}

PRICE_SCHEDULES_USD_PER_MILLION: dict[str, dict[str, float | None]] = {
    "gemini-helium": {"input": 1.5, "output": 7.5},
    "gemini-3.6-flash": {"input": 0.75, "output": 3.75},  # introductory through 2026-12-31; then 1.50 / 7.50
    "gemini-3.5-flash-lite": {"input": 0.3, "output": 2.5},
    "gemma-4-31b-it": {"input": 0.0, "output": 0.0},  # free on the Gemini API (no paid tier)
    "gemma-4-26b-a4b-it": {"input": 0.0, "output": 0.0},
    "gemini-3.1-flash-lite": {"input": 0.25, "output": 1.5},
    "gemini-3-flash-preview": {"input": 0.5, "output": 3.0},
    "gemini-2.0-flash-lite-001": {"input": 0.075, "output": 0.30},
    "gemini-2.5-pro": {"input": 1.25, "output": 10.0},
    "gemini-3-pro-preview": {"input": 2.0, "output": 12.0},
    "gemini-3.1-pro-preview": {"input": 2.0, "output": 12.0},
    "gemini-3.8-flash": {"input": 0.75, "output": 3.75},  # introductory through 2026-12-31; then 1.50 / 7.50
    "gemini-4-carbon": {"input": 4.0, "output": 20.0},
    "gemini-4-hydrogen": {"input": 1.5, "output": 7.5},
    "gemini-4-neon": {"input": 3.0, "output": 15.0},
}

MODEL_RELEASE_DATES: dict[str, str] = {
    "gemini-helium": "2026-12-18",
    "gemini-3.6-flash": "2026-07-21",
    "gemini-3.5-flash-lite": "2026-07-21",
    "gemma-4-31b-it": "2026-04-02",
    "gemma-4-26b-a4b-it": "2026-04-02",
    "gemini-3.1-flash-lite": "2026-03-03",
    "gemini-3-flash-preview": "2025-12-17",
    "gemini-2.0-flash-lite-001": "2025-02-25",
    "gemini-2.5-pro": "2025-06-17",
    "gemini-3-pro-preview": "2025-11-18",
    "gemini-3.1-pro-preview": "2026-02-19",
    "gemini-3.8-flash": "2026-09-02",
    "gemini-4-carbon": "2026-11-10",
    "gemini-4-hydrogen": "2026-11-12",
    "gemini-4-neon": "2026-11-18",
}

# Announced shutdown dates (ai.google.dev/gemini-api/docs/deprecations). Used by --model RETIRING.
MODEL_SHUTDOWN_DATES: dict[str, str] = {
    "gemini-3.1-flash-lite": "2027-05-07",
}

PROVIDER_ALIASES: dict[str, str] = {
    "gemini": "Gemini",
}

# Models that use thinking_level (Gemini 3+) vs thinking_budget (Gemini 2.5)
# Gemini 2.5 Pro: omitting thinking_budget uses dynamic thinking (128-32768 tokens)
THINKING_LEVEL_MODELS: set[str] = {
    "gemini-helium",
    "gemini-3.6-flash",
    "gemini-3.5-flash-lite",
    "gemma-4-31b-it",
    "gemma-4-26b-a4b-it",
    "gemini-3.1-flash-lite",
    "gemini-3-flash-preview",
    "gemini-3-pro-preview",
    "gemini-3.1-pro-preview",
    "gemini-3.8-flash",
    "gemini-4-carbon",
    "gemini-4-hydrogen",
    "gemini-4-neon",
}
THINKING_BUDGET_MODELS: set[str] = {"gemini-2.5-pro"}
REASONING_MODELS: set[str] = THINKING_LEVEL_MODELS | THINKING_BUDGET_MODELS
# Highest thinking_level per model when it isn't HIGH (docs: ai.google.dev/gemini-api/docs/thinking).
MAX_THINKING_LEVELS: dict[str, str] = {"gemini-helium": "XHIGH", "gemini-4-hydrogen": "XHIGH", "gemini-4-neon": "XHIGH"}

# google-genai 1.59's ThinkingLevel enum predates XHIGH; it passes the value through with a warning.
warnings.filterwarnings("ignore", message="XHIGH is not a valid ThinkingLevel")


@dataclass(frozen=True)
class GeminiResponse:
    payload: dict[str, Any]
    output_text: str


def require_api_key() -> str:
    api_key = os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise EnvironmentError("Missing GEMINI_API_KEY or GOOGLE_API_KEY for Gemini API access")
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


def default_thinking_config_for_model(model: str) -> dict[str, Any] | None:
    """Return the default thinking config for a model, or None if not a reasoning model."""
    if model in THINKING_LEVEL_MODELS:
        return {"thinking_level": MAX_THINKING_LEVELS.get(model, "HIGH"), "include_thoughts": True}
    if model in THINKING_BUDGET_MODELS:
        # Omit thinking_budget to use dynamic thinking (128-32768 tokens)
        return {"include_thoughts": True}
    return None


def supports_model(model: str) -> bool:
    return model in SUPPORTED_MODELS


def default_temperature_for_model(model: str) -> float | None:
    return MODEL_DEFAULT_TEMPERATURES.get(model)


def extract_usage_breakdown(payload: dict[str, Any]) -> TokenBreakdown | None:
    usage = payload.get("usage_metadata")
    if not isinstance(usage, dict):
        return None
    input_tokens = usage.get("prompt_token_count")
    output_tokens = usage.get("candidates_token_count")
    reasoning_tokens = usage.get("thoughts_token_count")
    return TokenBreakdown(
        input_tokens=input_tokens if isinstance(input_tokens, int) else None,
        reasoning_tokens=reasoning_tokens if isinstance(reasoning_tokens, int) else None,
        output_tokens=output_tokens if isinstance(output_tokens, int) else None,
    )


def calculate_cost_breakdown(payload: dict[str, Any], *, model: str) -> CostBreakdown | None:
    schedule = price_schedule_for_model(model)
    if schedule is None:
        return None
    tokens = extract_usage_breakdown(payload)
    if tokens is None:
        return None
    return compute_cost_breakdown(tokens, schedule, output_includes_reasoning=False)


def build_generate_content_request(
    *,
    system_prompt: str,
    user_prompt: str,
    model: str,
    max_output_tokens: int | None = None,
    temperature: float | None = None,
    top_p: float | None = None,
    top_k: int | None = None,
    thinking_config: dict[str, Any] | None = None,
    tools: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    config: dict[str, Any] = {"system_instruction": system_prompt}
    if max_output_tokens is None:
        defaults = MODEL_DEFAULTS.get(model, {})
        max_output_tokens = defaults.get("max_output_tokens")
    if max_output_tokens is not None:
        config["max_output_tokens"] = max_output_tokens
    if temperature is not None:
        config["temperature"] = temperature
    if top_p is not None:
        config["top_p"] = top_p
    if top_k is not None:
        config["top_k"] = top_k
    if thinking_config:
        config["thinking_config"] = thinking_config
    if tools:
        config["tools"] = tools

    return {
        "model": model,
        "contents": user_prompt,
        "config": config,
    }


def _serialize_response(response: Any) -> dict[str, Any]:
    if hasattr(response, "model_dump"):
        return response.model_dump(mode="json")
    if hasattr(response, "dict"):
        return response.dict()
    if hasattr(response, "json"):
        try:
            return json.loads(response.json())
        except (TypeError, json.JSONDecodeError):
            return {"raw": response.json()}
    return {"raw": str(response)}


def _extract_text_parts(payload: dict[str, Any], *, include_thoughts: bool) -> list[str]:
    candidates = payload.get("candidates")
    if not isinstance(candidates, list):
        return []
    chunks: list[str] = []
    for candidate in candidates:
        if not isinstance(candidate, dict):
            continue
        content = candidate.get("content")
        if not isinstance(content, dict):
            continue
        parts = content.get("parts")
        if not isinstance(parts, list):
            continue
        for part in parts:
            if not isinstance(part, dict):
                continue
            text = part.get("text")
            if not isinstance(text, str):
                continue
            is_thought = part.get("thought")
            if is_thought and not include_thoughts:
                continue
            chunks.append(text)
    return chunks


def extract_thinking_text(payload: dict[str, Any]) -> str:
    return "".join(entry["text"] for entry in _extract_part_entries(payload) if entry.get("thought") and entry.get("text"))


def _extract_part_entries(payload: dict[str, Any]) -> list[dict[str, Any]]:
    candidates = payload.get("candidates")
    if not isinstance(candidates, list):
        return []
    entries: list[dict[str, Any]] = []
    for candidate in candidates:
        if not isinstance(candidate, dict):
            continue
        content = candidate.get("content")
        if not isinstance(content, dict):
            continue
        parts = content.get("parts")
        if not isinstance(parts, list):
            continue
        for part in parts:
            if not isinstance(part, dict):
                continue
            text = part.get("text")
            if not isinstance(text, str) or not text:
                continue
            entries.append({"text": text, "thought": part.get("thought") is True})
    return entries


def _reconstruct_parts(
    output_text: str,
    thoughts_text: str,
) -> list[dict[str, Any]]:
    parts: list[dict[str, Any]] = []
    if thoughts_text:
        parts.append({"text": thoughts_text, "thought": True})
    if output_text:
        parts.append({"text": output_text, "thought": False})
    return parts


def reconstruct_stream_payload(chunk_payloads: list[dict[str, Any]]) -> dict[str, Any]:
    """One response payload from streamed chunks: the last chunk (usage, model_version), with one
    candidate holding the joined thought and output parts plus the candidate fields the stream
    reported (finish_reason, index, ...; kept from 2026-12-10, earlier records lack them)."""
    thoughts: list[str] = []
    outputs: list[str] = []
    candidate_meta: dict[str, Any] = {}
    role = None
    for chunk in chunk_payloads:
        for part in _extract_part_entries(chunk):
            (thoughts if part["thought"] else outputs).append(part["text"])
        for candidate in chunk.get("candidates") or []:
            if not isinstance(candidate, dict):
                continue
            candidate_meta.update({k: v for k, v in candidate.items() if k != "content" and v is not None})
            content = candidate.get("content")
            if isinstance(content, dict) and content.get("role"):
                role = content["role"]
    payload = dict(chunk_payloads[-1]) if chunk_payloads else {}
    payload["stream"] = True
    parts = _reconstruct_parts("".join(outputs), "".join(thoughts))
    if parts:
        content: dict[str, Any] = {"parts": parts}
        if role:
            content["role"] = role
        payload["candidates"] = [{**candidate_meta, "content": content}]
    return payload


def extract_output_text(payload: dict[str, Any]) -> str:
    return "".join(_extract_text_parts(payload, include_thoughts=False))


def send_generate_content_request(
    payload: dict[str, Any],
    *,
    api_key: str | None = None,
    stream: bool | None = None,
    stream_text_callback: Callable[[str], None] | None = None,
    sse_event_path: Path | None = None,
) -> GeminiResponse:
    from google import genai
    from google.genai import errors, types
    from httpx import HTTPTransport

    try:
        # The SDK sets no read timeout unless asked, so keepalive is what notices a dead connection.
        client_params: dict[str, Any] = {
            "http_options": types.HttpOptions(
                client_args={"transport": HTTPTransport(socket_options=KEEPALIVE_SOCKET_OPTIONS)}
            )
        }
        if api_key is not None:
            client_params["api_key"] = api_key
        with genai.Client(**client_params) as client:
            if stream:
                chunk_payloads: list[dict[str, Any]] = []
                sse_handle = None
                if sse_event_path is not None:
                    sse_event_path.parent.mkdir(parents=True, exist_ok=True)
                    sse_handle = sse_event_path.open("a", encoding="utf-8")
                try:
                    for chunk in client.models.generate_content_stream(
                        model=payload["model"],
                        contents=payload["contents"],
                        config=payload.get("config"),
                    ):
                        chunk_payload = _serialize_response(chunk)
                        if sse_handle is not None:
                            sse_handle.write(json.dumps(chunk_payload, ensure_ascii=True))
                            sse_handle.write("\n")
                        chunk_payloads.append(chunk_payload)
                        if stream_text_callback is not None:
                            for part in _extract_part_entries(chunk_payload):
                                stream_text_callback(part["text"])
                except Exception as exc:
                    raise_with_partial(exc, reconstruct_stream_payload(chunk_payloads) if chunk_payloads else None)
                finally:
                    if sse_handle is not None:
                        sse_handle.close()
                response_payload = reconstruct_stream_payload(chunk_payloads)
                return GeminiResponse(payload=response_payload, output_text=extract_output_text(response_payload))

            response = client.models.generate_content(
                model=payload["model"],
                contents=payload["contents"],
                config=payload.get("config"),
            )
    except errors.APIError as exc:
        raise RuntimeError(f"Gemini API error {exc.code}: {exc.message}") from exc

    response_payload = _serialize_response(response)
    output_text = getattr(response, "text", "")
    if not isinstance(output_text, str) or not output_text:
        output_text = extract_output_text(response_payload)
    return GeminiResponse(payload=response_payload, output_text=output_text)


def create_response(
    *,
    system_prompt: str,
    user_prompt: str,
    model: str,
    max_output_tokens: int | None = None,
    temperature: float | None = None,
    top_p: float | None = None,
    top_k: int | None = None,
    thinking_config: dict[str, Any] | None = None,
    tools: list[dict[str, Any]] | None = None,
    stream: bool | None = None,
    sse_event_path: Path | None = None,
    api_key: str | None = None,
) -> GeminiResponse:
    if thinking_config is None and supports_reasoning(model):
        thinking_config = default_thinking_config_for_model(model)
    payload = build_generate_content_request(
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        model=model,
        max_output_tokens=max_output_tokens,
        temperature=temperature,
        top_p=top_p,
        top_k=top_k,
        thinking_config=thinking_config,
        tools=tools,
    )
    return send_generate_content_request(
        payload,
        api_key=api_key or require_api_key(),
        stream=stream,
        sse_event_path=sse_event_path,
    )


def _format_setting(name: str, value: float | int | str) -> str:
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return f"{name}-{value}"


class GeminiAdapter(ProviderAdapter):
    name = "gemini"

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
        thinking_config = options.reasoning
        if thinking_config is None and supports_reasoning(model):
            thinking_config = default_thinking_config_for_model(model)
        return build_generate_content_request(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            model=model,
            max_output_tokens=options.max_output_tokens,
            temperature=options.temperature,
            top_p=options.top_p,
            top_k=options.top_k,
            thinking_config=thinking_config,
        )

    def request_max_tokens(self, request: dict[str, Any]) -> int | None:
        config = request.get("config")
        value = config.get("max_output_tokens") if isinstance(config, dict) else None
        return value if isinstance(value, int) else None

    def send(
        self,
        request: dict[str, Any],
        *,
        api_key: str,
        stream: bool,
        progress: Callable[[int], None] | None = None,
        sse_event_path: Path | None = None,
    ) -> SendResult:
        streamed = {"chars": 0}

        def on_text(delta: str) -> None:
            streamed["chars"] += len(delta)
            if progress is not None:
                progress(streamed["chars"])

        response = send_generate_content_request(
            request,
            api_key=api_key,
            stream=stream,
            stream_text_callback=on_text if stream else None,
            sse_event_path=sse_event_path,
        )
        return SendResult(payload=response.payload, output_text=response.output_text)

    def special_settings(self, options: RunOptions, model: str) -> str | None:
        settings: list[str] = []
        if options.temperature is not None:
            default_temp = default_temperature_for_model(model)
            if default_temp is None or options.temperature != default_temp:
                settings.append(_format_setting("temperature", options.temperature))
        if options.top_p is not None:
            settings.append(_format_setting("top_p", options.top_p))
        if options.top_k is not None:
            settings.append(_format_setting("top_k", options.top_k))
        return ",".join(settings) or None

    def input_text(self, request: dict[str, Any]) -> tuple[str, str]:
        config = request.get("config")
        system_text = (
            text_from_blocks(config.get("system_instruction")) if isinstance(config, dict) else ""
        )
        return system_text, text_from_blocks(request.get("contents"))

    def output_text(self, payload: dict[str, Any]) -> str:
        return extract_output_text(payload)

    def thinking_blocks(self, payload: dict[str, Any]) -> list[str]:
        return split_summary(extract_thinking_text(payload))

    def thinking_is_summary(self, payload: dict[str, Any]) -> bool:
        return True  # include_thoughts returns thought summaries

    def finish_reason(self, payload: dict[str, Any]) -> str | None:
        for candidate in payload.get("candidates") or []:
            if isinstance(candidate, dict) and candidate.get("finish_reason"):
                return candidate["finish_reason"]
        # A prompt blocked by Google's filter has no candidates; that's a complete (refused) response.
        feedback = payload.get("prompt_feedback")
        return feedback.get("block_reason") if isinstance(feedback, dict) else None

    def usage(self, payload: dict[str, Any]) -> TokenBreakdown | None:
        return extract_usage_breakdown(payload)

    def cost(self, payload: dict[str, Any], model: str) -> CostBreakdown | None:
        return calculate_cost_breakdown(payload, model=model)

    def price_schedule(self, model: str) -> dict[str, Any] | None:
        return price_schedule_for_model(model)


    def served_model(self, payload: dict[str, Any]) -> str | None:
        value = payload.get("model_version")
        return value if isinstance(value, str) else None


ADAPTER = GeminiAdapter()
