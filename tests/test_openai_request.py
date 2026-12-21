"""Tests for OpenAI request assembly."""

from __future__ import annotations

import pytest

from src.providers.openai import (  # noqa: E402
    build_response_request,
    calculate_cost_breakdown,
    default_reasoning_effort_for_model,
    display_model_name,
    extract_usage_breakdown,
    price_schedule_for_model,
)


def test_build_response_request_includes_system_and_user() -> None:
    payload = build_response_request(
        system_prompt="System text",
        user_prompt="User text",
        model="o3-2025-04-16",
        max_output_tokens=16,
    )
    assert payload["model"] == "o3-2025-04-16"
    assert payload["input"][0]["role"] == "system"
    assert payload["input"][1]["role"] == "user"


def test_build_response_request_supports_o3_parameters() -> None:
    payload = build_response_request(
        system_prompt="System text",
        user_prompt="User text",
        model="o3-2025-04-16",
        max_output_tokens=None,
        reasoning={"effort": "medium", "summary": "auto"},
        tools=[
            {
                "type": "function",
                "name": "noop",
                "description": "No-op tool.",
                "parameters": {"type": "object", "properties": {}},
            }
        ],
        tool_choice="auto",
    )

    assert payload["max_output_tokens"] == 100000
    assert payload["reasoning"]["effort"] == "medium"
    assert payload["tools"][0]["name"] == "noop"
    assert payload["tool_choice"] == "auto"


@pytest.mark.parametrize(
    ("model", "expected"),
    [
        ("o3-2025-04-16", 100000),
        ("o3-pro-2025-06-10", 100000),
        ("gpt-4o-2024-05-13", 64000),
        ("gpt-4.1-2025-04-14", 32768),
        ("gpt-4.1-mini-2025-04-14", 32768),
        ("gpt-4o-2024-11-20", 16384),
        ("gpt-4o-2024-08-06", 16384),
        ("gpt-4o-mini-2024-07-18", 16384),
        ("gpt-4-0613", 8192),
        ("gpt-5-2025-08-07", 128000),
        ("gpt-5-pro-2025-10-06", 272000),
        ("gpt-5-mini-2025-08-07", 128000),
        ("gpt-5-nano-2025-08-07", 128000),
        ("gpt-5.2-2025-12-11", 128000),
        ("gpt-5.2-pro-2025-12-11", 128000),
        ("gpt-5.4-2026-03-05", 128000),
        ("gpt-5.4-pro-2026-03-05", 128000),
        ("gpt-6.2-astra", 128000),
        ("gpt-6.3-astra", 128000),
        ("gpt-6-astra", 128000),
    ],
)
def test_build_response_request_uses_default_max_output_tokens(model: str, expected: int) -> None:
    payload = build_response_request(
        system_prompt="System text",
        user_prompt="User text",
        model=model,
        max_output_tokens=None,
    )
    assert payload["max_output_tokens"] == expected


def test_build_response_request_includes_temperature_when_set() -> None:
    payload = build_response_request(
        system_prompt="System text",
        user_prompt="User text",
        model="dummy-model",
        max_output_tokens=8,
        temperature=0.2,
    )
    assert payload["temperature"] == 0.2


def test_build_response_request_includes_top_p_when_set() -> None:
    payload = build_response_request(
        system_prompt="System text",
        user_prompt="User text",
        model="dummy-model",
        max_output_tokens=8,
        top_p=0.9,
    )
    assert payload["top_p"] == 0.9


def test_build_response_request_omits_empty_tools() -> None:
    payload = build_response_request(
        system_prompt="System text",
        user_prompt="User text",
        model="o3-2025-04-16",
        max_output_tokens=16,
        tools=[],
    )
    assert "tools" not in payload


def test_build_response_request_includes_streaming_flags() -> None:
    payload = build_response_request(
        system_prompt="System text",
        user_prompt="User text",
        model="o3-2025-04-16",
        max_output_tokens=16,
        stream=True,
        stream_options={"include_obfuscation": False},
    )
    assert payload["stream"] is True
    assert payload["stream_options"]["include_obfuscation"] is False


@pytest.mark.parametrize(
    ("model", "alias", "input_cost", "output_cost"),
    [
        ("o3-2025-04-16", "o3", 2.0, 8.0),
        ("gpt-4o-2024-05-13", "4o", 2.5, 10.0),
        ("gpt-4.1-2025-04-14", "GPT 4.1", 2.0, 8.0),
        ("gpt-4.1-mini-2025-04-14", "GPT 4.1 mini", 0.4, 1.6),
        ("gpt-4o-2024-11-20", "4o (Nov 2024)", 2.5, 10.0),
        ("gpt-4o-2024-08-06", "4o (Aug 2024)", 2.5, 10.0),
        ("gpt-4o-mini-2024-07-18", "4o mini", 0.15, 0.6),
        ("gpt-5-2025-08-07", "GPT 5", 1.25, 10.0),
        ("gpt-5.2-2025-12-11", "GPT 5.2", 1.75, 14.0),
        ("gpt-5.2-pro-2025-12-11", "GPT-5.2 Pro", 21.0, 168.0),
        ("gpt-5.4-2026-03-05", "GPT 5.4", 2.5, 15.0),
        ("gpt-5.4-pro-2026-03-05", "GPT 5.4 Pro", 30.0, 180.0),
        ("gpt-6.2-astra", "GPT 6.2 Astra", 8.0, 40.0),  # list price; see the promo note in openai.py
        ("gpt-6.3-astra", "GPT 6.3 Astra", 8.0, 40.0),
        ("gpt-6.2-astra-pro", "GPT 6.2 Astra Pro", 8.0, 40.0),
        ("gpt-6-astra", "GPT 6 Astra", 10.0, 50.0),
        ("gpt-4-0613", "GPT-4 update 1", 30.0, 60.0),
        ("o3-pro-2025-06-10", "o3-pro", 20.0, 80.0),
        ("gpt-5-pro-2025-10-06", "GPT 5 Pro", 15.0, 120.0),
        ("gpt-5-mini-2025-08-07", "GPT 5 mini", 0.25, 2.0),
        ("gpt-5-nano-2025-08-07", "GPT 5 nano", 0.05, 0.4),
    ],
)
def test_price_schedule_for_model_includes_units(
    model: str,
    alias: str,
    input_cost: float,
    output_cost: float,
) -> None:
    schedule = price_schedule_for_model(model)
    assert schedule is not None
    assert schedule["unit"] == "per_million_tokens"
    assert schedule["input"] == input_cost
    assert schedule["output"] == output_cost
    assert display_model_name(model) == alias


def test_extract_usage_breakdown_reads_openai_usage() -> None:
    payload = {
        "usage": {
            "input_tokens": 12,
            "output_tokens": 34,
            "output_tokens_details": {"reasoning_tokens": 5},
        }
    }
    breakdown = extract_usage_breakdown(payload)
    assert breakdown is not None
    assert breakdown.input_tokens == 12
    assert breakdown.output_tokens == 34
    assert breakdown.reasoning_tokens == 5


def test_calculate_cost_breakdown_uses_openai_rates() -> None:
    payload = {
        "usage": {
            "input_tokens": 10,
            "output_tokens": 30,
            "output_tokens_details": {"reasoning_tokens": 5},
        }
    }
    breakdown = calculate_cost_breakdown(payload, model="o3-2025-04-16")
    assert breakdown is not None
    assert breakdown.input_cost == pytest.approx(0.00002)
    assert breakdown.reasoning_cost == pytest.approx(0.00004)
    assert breakdown.output_cost == pytest.approx(0.0002)
    assert breakdown.total_cost == pytest.approx(0.00026)


def test_default_reasoning_effort_for_model() -> None:
    assert default_reasoning_effort_for_model("gpt-5.2-pro-2025-12-11") == "xhigh"
    assert default_reasoning_effort_for_model("gpt-5.4-2026-03-05") == "xhigh"
    assert default_reasoning_effort_for_model("gpt-5.4-pro-2026-03-05") == "xhigh"
    assert default_reasoning_effort_for_model("gpt-6.2-astra") == "max"
    assert default_reasoning_effort_for_model("gpt-6.3-astra") == "max"
    assert default_reasoning_effort_for_model("gpt-6.2-astra-pro") == "max"
    assert default_reasoning_effort_for_model("gpt-6-astra") == "max"
    assert default_reasoning_effort_for_model("o3-2025-04-16") == "high"
    assert default_reasoning_effort_for_model("gpt-5-2025-08-07") == "high"
    assert default_reasoning_effort_for_model("gpt-5.2-2025-12-11") == "high"
    assert default_reasoning_effort_for_model("gpt-4o-2024-05-13") is None
    assert default_reasoning_effort_for_model("gpt-4.1-2025-04-14") is None
    # Retiring 2026-12-11 batch: highest effort each model accepts (live-verified)
    assert default_reasoning_effort_for_model("o3-pro-2025-06-10") == "high"
    assert default_reasoning_effort_for_model("gpt-5-pro-2025-10-06") == "high"
    assert default_reasoning_effort_for_model("gpt-5-mini-2025-08-07") == "high"
    assert default_reasoning_effort_for_model("gpt-5-nano-2025-08-07") == "high"


# REASONING-MODE VARIANTS (archived as their own models)
def test_pro_variant_sends_base_model_in_pro_mode() -> None:
    from src.providers.base import RunOptions
    from src.providers.openai import ADAPTER

    payload = ADAPTER.build_request(
        system_prompt="S", user_prompt="U", model="gpt-6.2-astra-pro", options=RunOptions(), stream=True
    )
    assert payload["model"] == "gpt-6.2-astra"
    assert payload["reasoning"] == {"mode": "pro", "effort": "max", "summary": "detailed"}
    assert payload["max_output_tokens"] == 128000
    assert ADAPTER.api_model("gpt-6.2-astra-pro") == "gpt-6.2-astra"
    assert ADAPTER.storage("gpt-6.2-astra-pro") == ("openai", "gpt-6.2-astra-pro")


def test_base_model_stays_in_standard_mode() -> None:
    from src.providers.base import RunOptions
    from src.providers.openai import ADAPTER

    payload = ADAPTER.build_request(
        system_prompt="S", user_prompt="U", model="gpt-6.2-astra", options=RunOptions(), stream=True
    )
    assert "mode" not in payload["reasoning"]
