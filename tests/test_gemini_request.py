"""Tests for Gemini request assembly."""

from __future__ import annotations

import pytest

from src.providers.gemini import (
    build_generate_content_request,
    calculate_cost_breakdown,
    display_model_name,
    extract_usage_breakdown,
    price_schedule_for_model,
)


def test_build_generate_content_request_includes_system_and_user() -> None:
    payload = build_generate_content_request(
        system_prompt="System text",
        user_prompt="User text",
        model="gemini-2.0-flash-lite-001",
    )
    assert payload["model"] == "gemini-2.0-flash-lite-001"
    assert payload["contents"] == "User text"
    assert payload["config"]["system_instruction"] == "System text"


def test_build_generate_content_request_includes_optional_params() -> None:
    payload = build_generate_content_request(
        system_prompt="System text",
        user_prompt="User text",
        model="gemini-2.0-flash-lite-001",
        max_output_tokens=128,
        temperature=0.2,
        top_p=0.9,
        top_k=40,
        tools=[{"type": "function", "name": "noop"}],
    )
    assert payload["config"]["max_output_tokens"] == 128
    assert payload["config"]["temperature"] == 0.2
    assert payload["config"]["top_p"] == 0.9
    assert payload["config"]["top_k"] == 40
    assert payload["config"]["tools"][0]["name"] == "noop"


def test_build_generate_content_request_omits_empty_tools() -> None:
    payload = build_generate_content_request(
        system_prompt="System text",
        user_prompt="User text",
        model="gemini-2.0-flash-lite-001",
        tools=[],
    )
    assert "tools" not in payload["config"]


@pytest.mark.parametrize(
    ("model", "alias", "input_cost", "output_cost"),
    [
        ("gemini-2.0-flash-lite-001", "Gemini 2.0 Flash Lite", 0.075, 0.30),
        ("gemini-2.5-pro", "Gemini 2.5 Pro", 1.25, 10.0),
        ("gemini-3-pro-preview", "Gemini 3 Pro Preview", 2.0, 12.0),
        ("gemini-3.1-pro-preview", "Gemini 3.1 Pro", 2.0, 12.0),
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


def test_extract_usage_breakdown_reads_gemini_usage() -> None:
    payload = {
        "usage_metadata": {
            "prompt_token_count": 15,
            "candidates_token_count": 25,
            "thoughts_token_count": 5,
        }
    }
    breakdown = extract_usage_breakdown(payload)
    assert breakdown is not None
    assert breakdown.input_tokens == 15
    assert breakdown.output_tokens == 25
    assert breakdown.reasoning_tokens == 5


def test_calculate_cost_breakdown_uses_gemini_rates() -> None:
    payload = {
        "usage_metadata": {
            "prompt_token_count": 10,
            "candidates_token_count": 30,
            "thoughts_token_count": 5,
        }
    }
    breakdown = calculate_cost_breakdown(payload, model="gemini-3-pro-preview")
    assert breakdown is not None
    assert breakdown.input_cost == pytest.approx(0.00002)
    assert breakdown.reasoning_cost == pytest.approx(0.00006)
    assert breakdown.output_cost == pytest.approx(0.00036)
    assert breakdown.total_cost == pytest.approx(0.00044)


# STREAM RECONSTRUCTION
def test_reconstruct_stream_payload_keeps_finish_reason_and_joins_parts() -> None:
    from src.providers.gemini import extract_output_text, reconstruct_stream_payload

    chunks = [
        {"candidates": [{"content": {"role": "model", "parts": [{"text": "Think", "thought": True}]}, "index": 0}]},
        {"candidates": [{"content": {"role": "model", "parts": [{"text": "ing."}, {"text": "No, ", "thought": False}]}}]} ,
        {
            "candidates": [{"content": {"role": "model", "parts": [{"text": "17 x 23."}]}, "finish_reason": "STOP"}],
            "model_version": "gemini-4-neon",
            "usage_metadata": {"candidates_token_count": 5},
        },
    ]
    chunks[1]["candidates"][0]["content"]["parts"][0]["thought"] = True
    payload = reconstruct_stream_payload(chunks)
    candidate = payload["candidates"][0]
    assert candidate["finish_reason"] == "STOP"
    assert candidate["index"] == 0
    assert candidate["content"] == {
        "role": "model",
        "parts": [{"text": "Thinking.", "thought": True}, {"text": "No, 17 x 23.", "thought": False}],
    }
    assert payload["model_version"] == "gemini-4-neon"
    assert payload["usage_metadata"] == {"candidates_token_count": 5}
    assert payload["stream"] is True
    assert extract_output_text(payload) == "No, 17 x 23."


# GEMINI 4 / 3.8 FLASH DEFAULTS
@pytest.mark.parametrize(
    ("model", "level", "price"),
    [
        ("gemini-4-carbon", "HIGH", (4.0, 20.0)),
        ("gemini-4-neon", "XHIGH", (3.0, 15.0)),
        ("gemini-4-hydrogen", "XHIGH", (1.5, 7.5)),
        ("gemini-3.8-flash", "HIGH", (0.75, 3.75)),
    ],
)
def test_gemini_4_and_38_flash_defaults(model: str, level: str, price: tuple[float, float]) -> None:
    from src.providers.base import RunOptions
    from src.providers.gemini import ADAPTER

    request = ADAPTER.build_request(system_prompt="S", user_prompt="U", model=model, options=RunOptions(), stream=True)
    assert request["config"]["max_output_tokens"] == 65536
    assert request["config"]["thinking_config"] == {"thinking_level": level, "include_thoughts": True}
    assert "temperature" not in request["config"]
    schedule = ADAPTER.price_schedule(model)
    assert (schedule["input"], schedule["output"]) == price
