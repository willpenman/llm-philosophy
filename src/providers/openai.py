"""OpenAI Responses API adapter."""

from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path
from typing import Any, Callable

from src.costs import CostBreakdown, TokenBreakdown, compute_cost_breakdown
from src.providers.base import (
    KEEPALIVE_SOCKET_OPTIONS,
    READ_TIMEOUT_S,
    ProviderAdapter,
    RunOptions,
    SendResult,
    text_from_blocks,
    raise_with_partial,
    split_summary,
)
from src.rate_limits import RateLimit


DEFAULT_BASE_URL = "https://api.openai.com/v1"

MODEL_DEFAULTS: dict[str, dict[str, int | None]] = {
    "gpt-6.2-sol": {"max_output_tokens": 128000},
    "gpt-6.1-terra": {"max_output_tokens": 128000},
    "gpt-6.1-sol": {"max_output_tokens": 128000},
    "gpt-6-sol": {"max_output_tokens": 128000},
    "gpt-6-luna": {"max_output_tokens": 128000},
    "gpt-5.6-sol": {"max_output_tokens": 128000},
    "gpt-5.6-terra": {"max_output_tokens": 128000},
    "gpt-5.6-luna": {"max_output_tokens": 128000},
    "gpt-5.5-2026-04-23": {"max_output_tokens": 128000},
    "gpt-5.5-pro-2026-04-23": {"max_output_tokens": 128000},
    "gpt-5.4-mini-2026-03-17": {"max_output_tokens": 128000},
    "gpt-5.4-nano-2026-03-17": {"max_output_tokens": 128000},
    "gpt-5.3-codex": {"max_output_tokens": 128000},
    "gpt-5.1-2025-11-13": {"max_output_tokens": 128000},
    "gpt-6.3-astra": {"max_output_tokens": 128000},
    "gpt-6.2-astra": {"max_output_tokens": 128000},
    "gpt-6.2-astra-pro": {"max_output_tokens": 128000},
    "gpt-6-astra": {"max_output_tokens": 128000},
    "o3-2025-04-16": {"max_output_tokens": 100000},
    "gpt-4o-2024-05-13": {"max_output_tokens": 64000},
    "gpt-4.1-2025-04-14": {"max_output_tokens": 32768},
    "gpt-4.1-mini-2025-04-14": {"max_output_tokens": 32768},
    "gpt-4o-2024-11-20": {"max_output_tokens": 16384},
    "gpt-4o-2024-08-06": {"max_output_tokens": 16384},
    "gpt-4o-mini-2024-07-18": {"max_output_tokens": 16384},
    "gpt-5-2025-08-07": {"max_output_tokens": 128000},
    "gpt-5.2-2025-12-11": {"max_output_tokens": 128000},
    "gpt-5.2-pro-2025-12-11": {"max_output_tokens": 128000},
    "gpt-5.4-2026-03-05": {"max_output_tokens": 128000},
    "gpt-5.4-pro-2026-03-05": {"max_output_tokens": 128000},
    "gpt-4-0613": {"max_output_tokens": 8192},
    "o3-pro-2025-06-10": {"max_output_tokens": 100000},
    "gpt-5-pro-2025-10-06": {"max_output_tokens": 272000},
    "gpt-5-mini-2025-08-07": {"max_output_tokens": 128000},
    "gpt-5-nano-2025-08-07": {"max_output_tokens": 128000},
}

SUPPORTED_MODELS: set[str] = set(MODEL_DEFAULTS.keys())

PRICE_SCHEDULES_USD_PER_MILLION: dict[str, dict[str, float | None]] = {
    "gpt-6.2-sol": {"input": 2.0, "output": 10.0},
    "gpt-6.1-terra": {"input": 1.0, "output": 5.0},
    "gpt-6.1-sol": {"input": 2.0, "output": 10.0},
    "gpt-6-sol": {"input": 2.0, "output": 10.0},
    "gpt-6-luna": {"input": 0.1, "output": 0.5},
    "gpt-5.6-sol": {"input": 5.0, "output": 30.0},
    "gpt-5.6-terra": {"input": 2.0, "output": 12.0},
    "gpt-5.6-luna": {"input": 0.2, "output": 1.2},
    "gpt-5.5-2026-04-23": {"input": 5.0, "output": 30.0},
    "gpt-5.5-pro-2026-04-23": {"input": 30.0, "output": 180.0},
    "gpt-5.4-mini-2026-03-17": {"input": 0.75, "output": 4.5},
    "gpt-5.4-nano-2026-03-17": {"input": 0.2, "output": 1.25},
    "gpt-5.3-codex": {"input": 1.75, "output": 14.0},
    "gpt-5.1-2025-11-13": {"input": 1.25, "output": 10.0},
    "gpt-6.3-astra": {"input": 8.0, "output": 40.0},
    # List price. Will's org gets 50% off GPT-6.2 Astra until 2027-01-15 (billed as half the usage);
    # we keep list prices, so costs shown for runs in that window are double the charge.
    "gpt-6.2-astra": {"input": 8.0, "output": 40.0},
    "gpt-6.2-astra-pro": {"input": 8.0, "output": 40.0},  # same rates; pro bills its extra passes as tokens
    "gpt-6-astra": {"input": 10.0, "output": 50.0},
    "o3-2025-04-16": {"input": 2.0, "output": 8.0},
    "gpt-4o-2024-05-13": {"input": 2.5, "output": 10.0},
    "gpt-4.1-2025-04-14": {"input": 2.0, "output": 8.0},
    "gpt-4.1-mini-2025-04-14": {"input": 0.4, "output": 1.6},
    "gpt-4o-2024-11-20": {"input": 2.5, "output": 10.0},
    "gpt-4o-2024-08-06": {"input": 2.5, "output": 10.0},
    "gpt-4o-mini-2024-07-18": {"input": 0.15, "output": 0.6},
    "gpt-5-2025-08-07": {"input": 1.25, "output": 10.0},
    "gpt-5.2-2025-12-11": {"input": 1.75, "output": 14.0},
    "gpt-5.2-pro-2025-12-11": {"input": 21.0, "output": 168.0},
    "gpt-5.4-2026-03-05": {"input": 2.5, "output": 15.0},
    "gpt-5.4-pro-2026-03-05": {"input": 30.0, "output": 180.0},
    "gpt-4-0613": {"input": 30.0, "output": 60.0},
    "o3-pro-2025-06-10": {"input": 20.0, "output": 80.0},
    "gpt-5-pro-2025-10-06": {"input": 15.0, "output": 120.0},
    "gpt-5-mini-2025-08-07": {"input": 0.25, "output": 2.0},
    "gpt-5-nano-2025-08-07": {"input": 0.05, "output": 0.4},
}

MODEL_RELEASE_DATES: dict[str, str] = {
    "gpt-6.2-sol": "2026-11-17",
    "gpt-6.1-terra": "2026-10-26",
    "gpt-6.1-sol": "2026-09-29",
    "gpt-6-sol": "2026-09-22",
    "gpt-6-luna": "2026-09-22",
    "gpt-5.6-sol": "2026-07-09",
    "gpt-5.6-terra": "2026-07-09",
    "gpt-5.6-luna": "2026-07-09",
    "gpt-5.5-2026-04-23": "2026-04-23",
    "gpt-5.5-pro-2026-04-23": "2026-04-23",
    "gpt-5.4-mini-2026-03-17": "2026-03-17",
    "gpt-5.4-nano-2026-03-17": "2026-03-17",
    "gpt-5.3-codex": "2026-02-05",
    "gpt-5.1-2025-11-13": "2025-11-13",
    "gpt-6.3-astra": "2026-12-11",
    "gpt-6.2-astra": "2026-11-17",
    "gpt-6.2-astra-pro": "2026-11-17",
    "gpt-6-astra": "2026-09-03",
    "o3-2025-04-16": "2025-04-16",
    "gpt-4o-2024-05-13": "2024-05-13",
    "gpt-4.1-2025-04-14": "2025-04-14",
    "gpt-4.1-mini-2025-04-14": "2025-04-14",
    "gpt-4o-2024-11-20": "2024-11-20",
    "gpt-4o-2024-08-06": "2024-08-06",
    "gpt-4o-mini-2024-07-18": "2024-07-18",
    "gpt-5-2025-08-07": "2025-08-07",
    "gpt-5.2-2025-12-11": "2025-12-11",
    "gpt-5.2-pro-2025-12-11": "2025-12-11",
    "gpt-5.4-2026-03-05": "2026-03-05",
    "gpt-5.4-pro-2026-03-05": "2026-03-05",
    "gpt-4-0613": "2023-06-13",
    "o3-pro-2025-06-10": "2025-06-10",
    "gpt-5-pro-2025-10-06": "2025-08-07",  # announced with GPT-5; API snapshot dated 2025-10-06
    "gpt-5-mini-2025-08-07": "2025-08-07",
    "gpt-5-nano-2025-08-07": "2025-08-07",
}

# Provider-announced shutdown dates (source: GET /v1/models/{id} -> shutdown_date,
# cross-checked against developers.openai.com/api/docs/deprecations). Used by --model RETIRING.
MODEL_SHUTDOWN_DATES: dict[str, str] = {
    "gpt-5.4-nano-2026-03-17": "2027-04-01",
    "gpt-5.3-codex": "2027-04-01",
    "gpt-5.1-2025-11-13": "2027-04-01",
    "gpt-4-0613": "2026-10-23",
    "gpt-4o-2024-05-13": "2026-10-23",
    "o3-2025-04-16": "2026-12-11",
    "o3-pro-2025-06-10": "2026-12-11",
    "gpt-5-2025-08-07": "2026-12-11",
    "gpt-5-pro-2025-10-06": "2026-12-11",
    "gpt-5-mini-2025-08-07": "2026-12-11",
    "gpt-5-nano-2025-08-07": "2026-12-11",
    "gpt-4.1-2025-04-14": "2027-01-14",
    "gpt-4.1-mini-2025-04-14": "2027-01-14",
    "gpt-4o-2024-11-20": "2027-01-14",
    "gpt-4o-2024-08-06": "2027-01-14",
    "gpt-4o-mini-2024-07-18": "2027-01-14",
}

# Will's org rate limits (OpenAI limits page, 2026-12-04): model -> (shared-limit group, TPM, RPM).
# Runners pace each group to TARGET_FRACTION of these (src/rate_limits.py); see docs/providers/openai.md.
RATE_LIMITS: dict[str, tuple[str, int, int]] = {
    "gpt-6.2-sol": ("gpt-6.2-sol", 4_000_000, 10_000),
    "gpt-6.1-terra": ("gpt-6.1-terra", 4_000_000, 10_000),
    "gpt-6.1-sol": ("gpt-6.1-sol", 4_000_000, 10_000),
    "gpt-6-sol": ("gpt-6-sol", 4_000_000, 10_000),
    "gpt-6-luna": ("gpt-6-luna", 10_000_000, 10_000),
    "gpt-5.6-sol": ("gpt-5.6-sol", 4_000_000, 10_000),
    "gpt-5.6-terra": ("gpt-5.6-terra", 4_000_000, 10_000),
    "gpt-5.6-luna": ("gpt-5.6-luna", 10_000_000, 10_000),
    "gpt-5.5-2026-04-23": ("gpt-5.5", 4_000_000, 10_000),
    "gpt-5.5-pro-2026-04-23": ("gpt-5.5-pro", 1_000_000, 1_000),
    "gpt-5.4-mini-2026-03-17": ("gpt-5.4-mini", 10_000_000, 10_000),
    "gpt-5.4-nano-2026-03-17": ("gpt-5.4-nano", 10_000_000, 10_000),
    "gpt-5.3-codex": ("gpt-5.3-codex", 4_000_000, 10_000),
    "gpt-5.1-2025-11-13": ("gpt-5.1", 4_000_000, 10_000),
    "gpt-6.3-astra": ("gpt-6.3-astra", 4_000_000, 10_000),
    "gpt-6.2-astra": ("gpt-6.2-astra", 4_000_000, 10_000),
    "gpt-6.2-astra-pro": ("gpt-6.2-astra", 4_000_000, 10_000),  # same API model, so same limit
    "gpt-6-astra": ("gpt-6-astra", 4_000_000, 10_000),
    "o3-2025-04-16": ("o3", 2_000_000, 10_000),
    "o3-pro-2025-06-10": ("o3-pro", 200_000, 1_000),
    "gpt-4o-2024-05-13": ("gpt-4o", 2_000_000, 10_000),
    "gpt-4.1-2025-04-14": ("gpt-4.1", 2_000_000, 10_000),
    "gpt-4.1-mini-2025-04-14": ("gpt-4.1-mini", 10_000_000, 10_000),
    "gpt-4o-2024-11-20": ("gpt-4o", 2_000_000, 10_000),
    "gpt-4o-2024-08-06": ("gpt-4o", 2_000_000, 10_000),
    "gpt-4o-mini-2024-07-18": ("gpt-4o-mini", 10_000_000, 10_000),
    "gpt-5-2025-08-07": ("gpt-5", 4_000_000, 10_000),
    "gpt-5-pro-2025-10-06": ("gpt-5-pro", 400_000, 1_000),
    "gpt-5-mini-2025-08-07": ("gpt-5-mini", 10_000_000, 10_000),
    "gpt-5-nano-2025-08-07": ("gpt-5-nano", 10_000_000, 10_000),
    "gpt-5.2-2025-12-11": ("gpt-5.2", 4_000_000, 10_000),
    "gpt-5.2-pro-2025-12-11": ("gpt-5.2-pro", 400_000, 1_000),
    "gpt-5.4-2026-03-05": ("gpt-5.4", 4_000_000, 10_000),
    "gpt-5.4-pro-2026-03-05": ("gpt-5.4-pro", 400_000, 1_000),
}
DEFAULT_RATE_LIMIT: tuple[str, int, int] = ("*", 250_000, 3_000)  # applies to unlisted models

# TPM one in-flight request counts against, where it's far above the default budget
# (OUTPUT_TOKENS_PER_MINUTE). GPT-5.4 Pro's hidden internal turns each count ~50-60k against TPM,
# about every 2 minutes from ~4 minutes in, while billing ~1.2k output tokens/min; requests started
# together hit their turns together. 60k keeps even fully aligned turns under 50%: 3 at a time.
# Measured 2026-12-12 from x-ratelimit-remaining-tokens; see docs/providers/openai.md.
# Reasoning-mode variants archived as their own models: catalog id -> (API model id, reasoning.mode).
# From GPT-5.6, "pro" is a mode on the base model, not a separate id like gpt-5.4-pro. It stacks with
# reasoning.effort (live 2026-12-12), so pro at max effort is its own configuration; see docs/providers/openai.md.
REASONING_MODE_VARIANTS: dict[str, tuple[str, str]] = {
    "gpt-6.2-astra-pro": ("gpt-6.2-astra", "pro"),
}

REQUEST_TPM: dict[str, int] = {
    "gpt-5.5-pro-2026-04-23": 60_000,  # not measured; assumed to match GPT-5.4 Pro
    "gpt-5.4-pro-2026-03-05": 60_000,
}

MODEL_ALIASES: dict[str, str] = {
    "gpt-6.2-sol": "GPT 6.2 Sol",
    "gpt-6.1-terra": "GPT 6.1 Terra",
    "gpt-6.1-sol": "GPT 6.1 Sol",
    "gpt-6-sol": "GPT 6 Sol",
    "gpt-6-luna": "GPT 6 Luna",
    "gpt-5.6-sol": "GPT 5.6 Sol",
    "gpt-5.6-terra": "GPT 5.6 Terra",
    "gpt-5.6-luna": "GPT 5.6 Luna",
    "gpt-5.5-2026-04-23": "GPT 5.5",
    "gpt-5.5-pro-2026-04-23": "GPT 5.5 Pro",
    "gpt-5.4-mini-2026-03-17": "GPT 5.4 mini",
    "gpt-5.4-nano-2026-03-17": "GPT 5.4 nano",
    "gpt-5.3-codex": "GPT 5.3 Codex",
    "gpt-5.1-2025-11-13": "GPT 5.1",
    "gpt-6.3-astra": "GPT 6.3 Astra",
    "gpt-6.2-astra": "GPT 6.2 Astra",
    "gpt-6.2-astra-pro": "GPT 6.2 Astra Pro",
    "gpt-6-astra": "GPT 6 Astra",
    "o3-2025-04-16": "o3",
    "gpt-4o-2024-05-13": "4o",
    "gpt-4.1-2025-04-14": "GPT 4.1",
    "gpt-4.1-mini-2025-04-14": "GPT 4.1 mini",
    "gpt-4o-2024-11-20": "4o (Nov 2024)",
    "gpt-4o-2024-08-06": "4o (Aug 2024)",
    "gpt-4o-mini-2024-07-18": "4o mini",
    "gpt-5-2025-08-07": "GPT 5",
    "gpt-5.2-2025-12-11": "GPT 5.2",
    "gpt-5.2-pro-2025-12-11": "GPT-5.2 Pro",
    "gpt-5.4-2026-03-05": "GPT 5.4",
    "gpt-5.4-pro-2026-03-05": "GPT 5.4 Pro",
    "gpt-4-0613": "GPT-4 update 1",
    "o3-pro-2025-06-10": "o3-pro",
    "gpt-5-pro-2025-10-06": "GPT 5 Pro",
    "gpt-5-mini-2025-08-07": "GPT 5 mini",
    "gpt-5-nano-2025-08-07": "GPT 5 nano",
}

PROVIDER_ALIASES: dict[str, str] = {
    "openai": "OpenAI",
}

REASONING_MODELS: set[str] = {
    "gpt-6.2-sol",
    "gpt-6.1-terra",
    "gpt-6.1-sol",
    "gpt-6-sol",
    "gpt-6-luna",
    "gpt-5.6-sol",
    "gpt-5.6-terra",
    "gpt-5.6-luna",
    "gpt-5.5-2026-04-23",
    "gpt-5.5-pro-2026-04-23",
    "gpt-5.4-mini-2026-03-17",
    "gpt-5.4-nano-2026-03-17",
    "gpt-5.3-codex",
    "gpt-5.1-2025-11-13",
    "gpt-6.3-astra",
    "gpt-6.2-astra",
    "gpt-6.2-astra-pro",
    "gpt-6-astra",
    "o3-2025-04-16",
    "o3-pro-2025-06-10",
    "gpt-5-pro-2025-10-06",
    "gpt-5-mini-2025-08-07",
    "gpt-5-nano-2025-08-07",
    "gpt-5-2025-08-07",
    "gpt-5.2-2025-12-11",
    "gpt-5.2-pro-2025-12-11",
    "gpt-5.4-2026-03-05",
    "gpt-5.4-pro-2026-03-05",
}

@dataclass(frozen=True)
class OpenAIResponse:
    payload: dict[str, Any]
    output_text: str


def require_api_key(env_var: str = "OPENAI_API_KEY") -> str:
    api_key = os.getenv(env_var)
    if not api_key:
        raise EnvironmentError(f"Missing {env_var} for OpenAI API access")
    return api_key


def _normalize_base_url(base_url: str) -> str:
    if base_url.endswith("/responses"):
        return base_url[: -len("/responses")]
    return base_url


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


def default_reasoning_effort_for_model(model: str) -> str | None:
    """Return default reasoning effort for the model, or None if not a reasoning model."""
    if model.startswith(("gpt-6", "gpt-5.6")):
        return "max"
    if model in {
        "gpt-5.3-codex",
        "gpt-5.4-mini-2026-03-17",
        "gpt-5.4-nano-2026-03-17",
        "gpt-5.5-2026-04-23",
        "gpt-5.5-pro-2026-04-23",
        "gpt-5.2-pro-2025-12-11",
        "gpt-5.4-2026-03-05",
        "gpt-5.4-pro-2026-03-05",
    }:
        return "xhigh"
    if model in REASONING_MODELS:
        return "high"
    return None


def supports_model(model: str) -> bool:
    return model in SUPPORTED_MODELS


def extract_usage_breakdown(payload: dict[str, Any]) -> TokenBreakdown | None:
    usage = payload.get("usage")
    if not isinstance(usage, dict):
        return None
    input_tokens = usage.get("input_tokens")
    output_tokens = usage.get("output_tokens")
    reasoning_tokens = None
    details = usage.get("output_tokens_details")
    if isinstance(details, dict):
        reasoning_tokens = details.get("reasoning_tokens")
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
    return compute_cost_breakdown(tokens, schedule, output_includes_reasoning=True)


def _content_item(text: str) -> dict[str, str]:
    return {"type": "input_text", "text": text}


def build_response_request(
    *,
    system_prompt: str,
    user_prompt: str,
    model: str,
    max_output_tokens: int | None,
    temperature: float | None = None,
    top_p: float | None = None,
    reasoning: dict[str, Any] | None = None,
    tools: list[dict[str, Any]] | None = None,
    tool_choice: dict[str, Any] | str | None = None,
    seed: int | None = None,
    metadata: dict[str, Any] | None = None,
    stream: bool | None = None,
    stream_options: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if max_output_tokens is None:
        defaults = MODEL_DEFAULTS.get(model, {})
        max_output_tokens = defaults.get("max_output_tokens")
    if max_output_tokens is None:
        raise ValueError(
            "max_output_tokens must be set (model defaults are not yet configured)"
        )

    payload: dict[str, Any] = {
        "model": model,
        "input": [
            {"role": "system", "content": [_content_item(system_prompt)]},
            {"role": "user", "content": [_content_item(user_prompt)]},
        ],
        "max_output_tokens": max_output_tokens,
    }
    if temperature is not None:
        payload["temperature"] = temperature
    if top_p is not None:
        payload["top_p"] = top_p
    if reasoning is not None:
        payload["reasoning"] = reasoning
    if tools:
        payload["tools"] = tools
    if tool_choice is not None:
        payload["tool_choice"] = tool_choice
    if seed is not None:
        payload["seed"] = seed
    if metadata:
        payload["metadata"] = metadata
    if stream is not None:
        payload["stream"] = stream
    if stream_options is not None:
        payload["stream_options"] = stream_options
    return payload


def _model_dump(value: Any) -> dict[str, Any]:
    if isinstance(value, dict):
        return value
    dump = getattr(value, "model_dump", None)
    if callable(dump):
        try:
            return dump(mode="json", exclude_none=True, warnings="none")
        except TypeError:
            return dump()
    legacy_dump = getattr(value, "dict", None)
    if callable(legacy_dump):
        return legacy_dump()
    raise TypeError(f"Unsupported OpenAI payload type: {type(value)!r}")


def _extract_output_text_from_stream(events: list[dict[str, Any]]) -> str:
    chunks: list[str] = []
    response_payload: dict[str, Any] | None = None
    for event in events:
        event_type = event.get("type")
        if event_type == "response.output_text.delta":
            delta = event.get("delta")
            if isinstance(delta, str):
                chunks.append(delta)
        elif event_type in {"response.output_text.done", "response.text.done"}:
            if not chunks:
                text = event.get("text")
                if isinstance(text, str):
                    chunks.append(text)
        elif event_type == "response.completed":
            response = event.get("response")
            if isinstance(response, dict):
                response_payload = response
    if chunks:
        return "".join(chunks)
    if response_payload:
        return extract_output_text(response_payload)
    return ""


def _coalesce_reasoning_summary_parts(
    *,
    done_order: list[tuple[int | None, str]],
    delta_chunks: dict[int, list[str]],
) -> list[str]:
    parts: list[str] = []
    used_indices: set[int] = set()
    for index, text in done_order:
        if isinstance(text, str) and text:
            parts.append(text)
            if isinstance(index, int):
                used_indices.add(index)
            continue
        if isinstance(index, int):
            deltas = delta_chunks.get(index)
            if isinstance(deltas, list) and deltas:
                parts.append("".join(deltas))
                used_indices.add(index)
    for index in sorted(delta_chunks):
        if index in used_indices:
            continue
        deltas = delta_chunks.get(index)
        if isinstance(deltas, list) and deltas:
            parts.append("".join(deltas))
    return parts


def extract_reasoning_summary_from_stream(
    stream_capture: dict[str, Any] | None,
) -> str | None:
    if not isinstance(stream_capture, dict):
        return None
    done_order = stream_capture.get("reasoning_summary_done_order")
    delta_chunks = stream_capture.get("reasoning_summary_deltas")
    if not isinstance(done_order, list) or not isinstance(delta_chunks, dict):
        return None
    summary_parts = _coalesce_reasoning_summary_parts(
        done_order=done_order,
        delta_chunks=delta_chunks,
    )
    if not summary_parts:
        return None
    return "\n\n\n".join(summary_parts)


def _partial_payload(events: list[dict[str, Any]]) -> dict[str, Any] | None:
    """A response rebuilt from a stream that ended early (the API sends the whole one only at the end).

    Keeps the latest response snapshot (id, model, status "in_progress"), with `output` made of the items that
    finished plus the text and reasoning summaries received for those that didn't.
    """
    payload: dict[str, Any] | None = None
    items: dict[int, dict[str, Any]] = {}
    done: set[int] = set()
    texts: dict[tuple[int, str, int], list[str]] = {}
    for event in events:
        if isinstance(event.get("response"), dict):
            payload = dict(event["response"])
        index = event.get("output_index")
        if not isinstance(index, int):
            continue
        kind = event.get("type")
        if kind in {"response.output_item.added", "response.output_item.done"} and isinstance(event.get("item"), dict):
            items[index] = dict(event["item"])
            if kind == "response.output_item.done":
                done.add(index)
        elif kind == "response.output_text.delta":
            texts.setdefault((index, "content", event.get("content_index") or 0), []).append(event.get("delta") or "")
        elif kind == "response.reasoning_summary_text.delta":
            texts.setdefault((index, "summary", event.get("summary_index") or 0), []).append(event.get("delta") or "")
    if payload is None:
        return None
    for (index, field, _), chunks in sorted(texts.items()):
        if index in done:
            continue
        item = items.setdefault(index, {"type": "message" if field == "content" else "reasoning"})
        part_type = "output_text" if field == "content" else "summary_text"
        item[field] = [*(item.get(field) or []), {"type": part_type, "text": "".join(chunks)}]
    if items:
        payload["output"] = [items[index] for index in sorted(items)]
    return payload


def send_response_request(
    payload: dict[str, Any],
    *,
    api_key: str,
    base_url: str = DEFAULT_BASE_URL,
    timeout_s: float = 600,
    read_timeout_s: float = READ_TIMEOUT_S,
    progress_callback: Callable[[int], None] | None = None,
    stream_text_callback: Callable[[str], None] | None = None,
    sse_event_path: Path | None = None,
    stream_capture: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Send a request to OpenAI's Responses API.

    Args:
        timeout_s: General timeout for connect/write/pool operations.
        read_timeout_s: Timeout for reading between streamed chunks. Extended thinking
            models like GPT-5.2 Pro with "xhigh" reasoning may think for several minutes
            before sending any output, causing idle periods that exceed typical read
            timeouts. The shared default is high to accommodate this.
    """
    # Lazy import to avoid requiring SDK for response reading
    from httpx import HTTPTransport, Timeout
    from openai import APIConnectionError, APIStatusError, DefaultHttpxClient, OpenAI, OpenAIError

    # Use httpx Timeout to set separate read timeout for streaming.
    # The read timeout governs idle time between chunks - critical for models
    # that do extended thinking before streaming any output.
    timeout = Timeout(
        connect=timeout_s,
        read=read_timeout_s,
        write=timeout_s,
        pool=timeout_s,
    )
    try:
        client = OpenAI(
            api_key=api_key,
            base_url=_normalize_base_url(base_url),
            timeout=timeout,
            http_client=DefaultHttpxClient(
                timeout=timeout, transport=HTTPTransport(socket_options=KEEPALIVE_SOCKET_OPTIONS)
            ),
        )
        if payload.get("stream") is True:
            streamed_chars = 0
            events: list[dict[str, Any]] = []
            response_payload: dict[str, Any] | None = None
            summary_chunks: dict[int, list[str]] = {}
            summary_done_order: list[tuple[int | None, str]] = []
            sse_handle = None
            if sse_event_path is not None:
                sse_event_path.parent.mkdir(parents=True, exist_ok=True)
                sse_handle = sse_event_path.open("a", encoding="utf-8")
            try:
                stream = client.responses.create(**payload)
                for event in stream:
                    event_payload = _model_dump(event)
                    events.append(event_payload)
                    if sse_handle is not None:
                        sse_handle.write(json.dumps(event_payload, ensure_ascii=True))
                        sse_handle.write("\n")
                    event_type = event_payload.get("type")
                    if event_type == "response.output_text.delta":
                        delta = event_payload.get("delta")
                        if isinstance(delta, str):
                            streamed_chars += len(delta)
                            if stream_text_callback is not None:
                                stream_text_callback(delta)
                            if progress_callback is not None:
                                progress_callback(streamed_chars)
                    elif event_type == "response.reasoning_summary_text.delta":
                        delta = event_payload.get("delta")
                        index = event_payload.get("summary_index")
                        if isinstance(delta, str) and isinstance(index, int):
                            summary_chunks.setdefault(index, []).append(delta)
                    elif event_type == "response.reasoning_summary_part.done":
                        index = event_payload.get("summary_index")
                        part = event_payload.get("part")
                        if isinstance(index, int) and isinstance(part, dict):
                            text = part.get("text")
                            if isinstance(text, str):
                                summary_done_order.append((index, text))
                        elif isinstance(part, dict):
                            text = part.get("text")
                            if isinstance(text, str):
                                summary_done_order.append((None, text))
                    elif event_type in {"response.completed", "response.incomplete", "response.failed"}:
                        response = event_payload.get("response")
                        if isinstance(response, dict):
                            response_payload = response
            except Exception as exc:
                raise_with_partial(exc, _partial_payload(events))
            finally:
                if sse_handle is not None:
                    sse_handle.close()
            if stream_capture is not None:
                stream_capture["reasoning_summary_done_order"] = summary_done_order
                stream_capture["reasoning_summary_deltas"] = summary_chunks
            return response_payload or _partial_payload(events) or {}
        response = client.responses.create(**payload)
        return _model_dump(response)
    except APIStatusError as exc:
        body = exc.body
        detail = str(exc)
        if body is not None:
            detail = f"{detail} | body={json.dumps(body, ensure_ascii=True)}"
        raise RuntimeError(f"OpenAI API error {exc.status_code}: {detail}") from exc
    except APIConnectionError as exc:
        raise RuntimeError(f"OpenAI API connection error: {exc}") from exc
    except OpenAIError as exc:
        raise RuntimeError(f"OpenAI API error: {exc}") from exc


def extract_output_text(payload: dict[str, Any]) -> str:
    if payload.get("stream") is True:
        events = payload.get("events", [])
        if isinstance(events, list):
            events_list = [event for event in events if isinstance(event, dict)]
            return _extract_output_text_from_stream(events_list)

    output_text = payload.get("output_text")
    if isinstance(output_text, str):
        return output_text

    outputs = payload.get("output", [])
    if isinstance(outputs, list):
        chunks: list[str] = []
        for item in outputs:
            if not isinstance(item, dict):
                continue
            if item.get("type") != "message":
                continue
            content = item.get("content", [])
            if not isinstance(content, list):
                continue
            for part in content:
                if not isinstance(part, dict):
                    continue
                if part.get("type") != "output_text":
                    continue
                text = part.get("text")
                if isinstance(text, str):
                    chunks.append(text)
        if chunks:
            return "\n".join(chunks)
    return ""


def create_response(
    *,
    system_prompt: str,
    user_prompt: str,
    model: str,
    max_output_tokens: int | None,
    temperature: float | None = None,
    top_p: float | None = None,
    reasoning: dict[str, Any] | None = None,
    tools: list[dict[str, Any]] | None = None,
    tool_choice: dict[str, Any] | str | None = None,
    seed: int | None = None,
    metadata: dict[str, Any] | None = None,
    stream: bool | None = None,
    stream_options: dict[str, Any] | None = None,
    sse_event_path: Path | None = None,
    api_key: str | None = None,
    base_url: str = DEFAULT_BASE_URL,
    timeout_s: float = 600,
) -> OpenAIResponse:
    payload = build_response_request(
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        model=model,
        max_output_tokens=max_output_tokens,
        temperature=temperature,
        top_p=top_p,
        reasoning=reasoning,
        tools=tools,
        tool_choice=tool_choice,
        seed=seed,
        metadata=metadata,
        stream=stream,
        stream_options=stream_options,
    )
    response_payload = send_response_request(
        payload,
        api_key=api_key or require_api_key(),
        base_url=base_url,
        timeout_s=timeout_s,
        sse_event_path=sse_event_path,
    )
    return OpenAIResponse(
        payload=response_payload,
        output_text=extract_output_text(response_payload),
    )


def _attach_reasoning_summary(payload: dict[str, Any], summary: str | None) -> None:
    """Store a streamed reasoning summary inside the payload's reasoning item."""
    if not summary:
        return
    for item in payload.get("output") or []:
        if not isinstance(item, dict) or item.get("type") != "reasoning":
            continue
        if not item.get("summary"):
            item["summary"] = [{"type": "summary_text", "text": summary}]
        break


class OpenAIAdapter(ProviderAdapter):
    name = "openai"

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

    def rate_limit(self, model: str) -> tuple[str, RateLimit] | None:
        group, tpm, rpm = RATE_LIMITS.get(model, DEFAULT_RATE_LIMIT)
        if model in REQUEST_TPM:
            return group, RateLimit(tpm=tpm, rpm=rpm, request_tpm=REQUEST_TPM[model])
        return group, RateLimit(tpm=tpm, rpm=rpm)

    def require_api_key(self) -> str:
        return require_api_key()

    def api_model(self, model: str) -> str:
        variant = REASONING_MODE_VARIANTS.get(model)
        return variant[0] if variant is not None else model

    def build_request(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        model: str,
        options: RunOptions,
        stream: bool,
    ) -> dict[str, Any]:
        reasoning = options.reasoning
        if reasoning is None:
            effort = default_reasoning_effort_for_model(model)
            if effort is not None:
                reasoning = {"effort": effort, "summary": "detailed"}
        variant = REASONING_MODE_VARIANTS.get(model)
        if variant is not None and isinstance(reasoning, dict):
            reasoning = {"mode": variant[1], **reasoning}
        max_output_tokens = options.max_output_tokens
        if max_output_tokens is None:
            max_output_tokens = MODEL_DEFAULTS.get(model, {}).get("max_output_tokens")
        return build_response_request(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            model=self.api_model(model),
            max_output_tokens=max_output_tokens,
            temperature=options.temperature,
            top_p=options.top_p,
            reasoning=reasoning,
            seed=options.seed,
            stream=stream,
        )

    def request_max_tokens(self, request: dict[str, Any]) -> int | None:
        value = request.get("max_output_tokens")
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
        chunks: list[str] = []
        capture: dict[str, Any] | None = {} if stream else None
        payload = send_response_request(
            request,
            api_key=api_key,
            progress_callback=progress if stream else None,
            stream_text_callback=chunks.append if stream else None,
            sse_event_path=sse_event_path,
            stream_capture=capture,
        )
        _attach_reasoning_summary(payload, extract_reasoning_summary_from_stream(capture))
        text = extract_output_text(payload)
        if stream and chunks and not text:
            text = "".join(chunks)
        return SendResult(payload=payload, output_text=text)

    def input_text(self, request: dict[str, Any]) -> tuple[str, str]:
        system_text = ""
        user_text = ""
        for item in request.get("input") or []:
            if not isinstance(item, dict):
                continue
            if item.get("role") == "system":
                system_text = text_from_blocks(item.get("content"))
            elif item.get("role") == "user":
                user_text = text_from_blocks(item.get("content"))
        return system_text, user_text

    def output_text(self, payload: dict[str, Any]) -> str:
        return extract_output_text(payload)

    def thinking_blocks(self, payload: dict[str, Any]) -> list[str]:
        # Each reasoning item has any number of summary parts, often none (GPT-6.2 Astra returns dozens of empty items)
        blocks: list[str] = []
        for item in payload.get("output") or []:
            if item.get("type") == "reasoning":
                sections = [s for part in item.get("summary") or [] for s in split_summary(part.get("text") or "")]
                blocks += sections or [""]
        return blocks

    def thinking_is_summary(self, payload: dict[str, Any]) -> bool:
        return True  # OpenAI never returns raw reasoning

    def finish_reason(self, payload: dict[str, Any]) -> str | None:
        status = payload.get("status")  # "incomplete" is a finished answer that hit a limit or filter
        return status if status in {"completed", "incomplete"} else None

    def usage(self, payload: dict[str, Any]) -> TokenBreakdown | None:
        return extract_usage_breakdown(payload)

    def cost(self, payload: dict[str, Any], model: str) -> CostBreakdown | None:
        return calculate_cost_breakdown(payload, model=model)

    def price_schedule(self, model: str) -> dict[str, Any] | None:
        return price_schedule_for_model(model)

    def reasoning_disabled(self, options: RunOptions, model: str) -> bool:
        effort = options.reasoning.get("effort") if isinstance(options.reasoning, dict) else None
        return (
            supports_reasoning(model)
            and isinstance(effort, str)
            and effort.lower() in {"none", "off", "disabled"}
        )


ADAPTER = OpenAIAdapter()
