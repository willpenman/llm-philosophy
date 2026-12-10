"""OpenRouter adapter, offline: request defaults, stream reconstruction, usage, catalog wiring."""

from __future__ import annotations

from datetime import date
import io
import json

import pytest

from src.models import ModelSpec, adapter_for, adapter_for_record, retiring_models
from src.providers import openrouter
from src.providers.base import RunOptions

ARGON = "gemini-4-argon"


# REQUEST DEFAULTS
def test_argon_request_defaults() -> None:
    payload = openrouter.ADAPTER.build_request(
        system_prompt="System.", user_prompt="User.", model=ARGON, options=RunOptions(), stream=True
    )
    assert payload["model"] == "google/gemini-4-argon"
    assert payload["messages"] == [
        {"role": "system", "content": "System."},
        {"role": "user", "content": "User."},
    ]
    assert payload["max_tokens"] == 65536  # Google's documented synchronous max
    assert payload["reasoning"] == {"effort": "high"}  # highest of low/medium/high
    # Pinned to Google's hosts; never another host, never with our parameters dropped.
    assert payload["provider"] == {
        "only": ["google-vertex", "google-ai-studio"],
        "allow_fallbacks": False,
        "require_parameters": True,
    }
    assert payload["stream"] is True
    assert "temperature" not in payload


def test_argon_request_overrides() -> None:
    payload = openrouter.ADAPTER.build_request(
        system_prompt="S",
        user_prompt="U",
        model=ARGON,
        options=RunOptions(max_output_tokens=100, reasoning={"effort": "low"}, temperature=0.5),
        stream=False,
    )
    assert payload["max_tokens"] == 100
    assert payload["reasoning"] == {"effort": "low"}
    assert payload["temperature"] == 0.5
    assert payload["stream"] is False


# STREAM RECONSTRUCTION (events shaped like a real Argon stream, 2026-12-10)
def _sse(*events: object) -> io.BytesIO:
    lines = [": OPENROUTER PROCESSING", ""]
    for event in events:
        lines += [f"data: {json.dumps(event)}", ""]
    lines += ["data: [DONE]", ""]
    return io.BytesIO("\n".join(lines).encode())


def _chunk(delta: dict, finish: str | None = None, **top: object) -> dict:
    return {
        "id": "gen-1",
        "object": "chat.completion.chunk",
        "created": 1796942765,
        "model": "google/gemini-4-argon",
        "provider": "Google",
        "choices": [{"index": 0, "delta": delta, "finish_reason": finish, "native_finish_reason": finish and "STOP"}],
        **top,
    }


def test_reconstructs_content_reasoning_and_usage() -> None:
    usage = {"prompt_tokens": 56, "completion_tokens": 448, "completion_tokens_details": {"reasoning_tokens": 419}}
    stream = _sse(
        _chunk({"role": "assistant", "content": "", "reasoning": "**Testing**\n\n",
                "reasoning_details": [{"type": "reasoning.text", "text": "**Testing**\n\n", "format": "google-gemini-v1", "index": 0}]}),
        _chunk({"role": "assistant", "reasoning": "More.", "reasoning_details": [{"type": "reasoning.text", "text": "More.", "index": 0}]}),
        _chunk({"role": "assistant", "content": "No, 391 is"}),
        _chunk({"role": "assistant", "content": " 17 x 23."}),
        _chunk({"role": "assistant", "content": "", "reasoning_details": [{"type": "reasoning.encrypted", "data": "AY89", "format": "google-gemini-v1", "index": 0}]}),
        _chunk({"role": "assistant", "content": ""}, finish="stop", service_tier="default", usage=usage),
    )
    payload = openrouter.reconstruct_stream_payload(list(openrouter._iter_sse_events(stream)))
    message = payload["choices"][0]["message"]
    assert message["content"] == "No, 391 is 17 x 23."
    assert message["reasoning"] == "**Testing**\n\nMore."
    assert message["reasoning_details"] == [
        {"type": "reasoning.text", "text": "**Testing**\n\nMore.", "format": "google-gemini-v1", "index": 0},
        {"type": "reasoning.encrypted", "data": "AY89", "format": "google-gemini-v1", "index": 0},
    ]
    assert payload["choices"][0]["finish_reason"] == "stop"
    assert payload["choices"][0]["native_finish_reason"] == "STOP"
    assert payload["object"] == "chat.completion"
    assert payload["model"] == "google/gemini-4-argon"
    assert payload["provider"] == "Google"
    assert payload["usage"] == usage

    tokens = openrouter.ADAPTER.usage(payload)
    assert (tokens.input_tokens, tokens.reasoning_tokens, tokens.output_tokens) == (56, 419, 448)
    cost = openrouter.ADAPTER.cost(payload, ARGON)
    assert cost is not None and cost.total_cost == pytest.approx((56 * 4 + 448 * 20) / 1e6)
    assert openrouter.ADAPTER.output_text(payload) == "No, 391 is 17 x 23."


def test_stream_error_event_raises() -> None:
    stream = _sse(_chunk({"content": "partial"}), {"error": {"code": 502, "message": "upstream died"}})
    with pytest.raises(RuntimeError, match="upstream died"):
        list(openrouter._iter_sse_events(stream))


# CATALOG WIRING
def test_argon_is_stored_and_read_as_a_gemini_model_via_openrouter() -> None:
    assert adapter_for(ARGON).name == "openrouter"
    assert openrouter.ADAPTER.storage(ARGON) == ("gemini", ARGON)
    assert openrouter.ADAPTER.served_by(ARGON, {"provider": "Google"}) == {
        "api": "openrouter",
        "host": "Google",
        "pinned": ["google-vertex", "google-ai-studio"],
    }
    assert adapter_for_record("gemini", "openrouter").name == "openrouter"
    assert adapter_for_record("gemini").name == "gemini"
    assert openrouter.ADAPTER.display_provider("gemini") == "Google (via OpenRouter)"


def test_argon_is_retiring_then_unreachable_after_its_shutdown_date() -> None:
    assert ARGON in {s.model for s in retiring_models(date(2026, 12, 10))}
    past = ModelSpec("gemini", ARGON, "Gemini 4 Argon", "openrouter", shutdown_date="2000-01-01")
    assert past.unreachable


def test_api_key_accepts_either_env_name(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.setenv("OPEN_ROUTER_API_KEY", "k")
    assert openrouter.require_api_key() == "k"
