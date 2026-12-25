"""Live Grok API tests.

Marked as live because they incur cost and require API access.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import pytest

from src.providers.grok import (  # noqa: E402
    ADAPTER,
    MODEL_DEFAULTS,
    build_chat_completion_request,
    create_chat_completion,
    require_api_key,
    send_chat_completion_request,
)

ROOT = Path(__file__).resolve().parents[1]


def _load_dotenv_if_present() -> None:
    env_path = ROOT / ".env"
    if not env_path.exists():
        return
    for raw_line in env_path.read_text().splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        os.environ.setdefault(key, value)


def _skip_if_live_disabled() -> None:
    _load_dotenv_if_present()
    if os.getenv("RUN_LIVE_GROK") != "1":
        pytest.skip("Set RUN_LIVE_GROK=1 to enable live Grok tests.")
    if not os.getenv("XAI_API_KEY"):
        pytest.skip("Missing XAI_API_KEY for live Grok tests.")


def _create_completion_or_skip_on_server_error(request: pytest.FixtureRequest, **kwargs):
    try:
        return create_chat_completion(**kwargs)
    except RuntimeError as exc:
        message = str(exc)
        if "server_error" in message or "Internal Server Error" in message:
            pytest.skip(
                f"Grok server error in {request.node.nodeid}; retry live test."
            )
        raise


def _payload_with_reasoning_effort(model: str) -> dict[str, Any]:
    payload = build_chat_completion_request(
        system_prompt="You are a test harness. Reply with OK.",
        user_prompt="Reply with OK.",
        model=model,
        max_output_tokens=16,
        stream=False,
    )
    payload["reasoning_effort"] = "medium"
    return payload


@pytest.mark.live
@pytest.mark.parametrize("model", ["grok-4-1-fast-reasoning"])
def test_grok_accepts_system_prompt_live(
    request: pytest.FixtureRequest, model: str
) -> None:
    _skip_if_live_disabled()
    response = _create_completion_or_skip_on_server_error(
        request=request,
        system_prompt="You are a test harness. Reply with OK.",
        user_prompt="Reply with OK.",
        model=model,
        max_output_tokens=16,
        stream=False,
    ) 
    assert "OK" in response.output_text.upper()


@pytest.mark.live
@pytest.mark.parametrize("model", ["grok-3", "grok-4-1-fast-reasoning", "grok-2-vision-1212"])
def test_grok_accepts_temperature_live(
    request: pytest.FixtureRequest, model: str
) -> None:
    _skip_if_live_disabled()
    response = _create_completion_or_skip_on_server_error(
        request=request,
        system_prompt="You are a test harness. Reply with OK.",
        user_prompt="Reply with OK.",
        model=model,
        max_output_tokens=16,
        temperature=0.2,
        stream=False,
    )
    assert "OK" in response.output_text.upper()


@pytest.mark.live
@pytest.mark.parametrize("model", ["grok-3", "grok-2-vision-1212"])
def test_grok_rejects_reasoning_effort_live(
    request: pytest.FixtureRequest, model: str
) -> None:
    _skip_if_live_disabled()
    payload = _payload_with_reasoning_effort(model)
    try:
        send_chat_completion_request(payload, api_key=require_api_key())
    except RuntimeError as exc:
        message = str(exc)
        if "server_error" in message or "Internal Server Error" in message:
            pytest.skip(
                f"Grok server error in {request.node.nodeid}; retry live test."
            )
        if "reasoning" not in message and "reasoning_effort" not in message:
            raise
    else:
        raise AssertionError("Expected reasoning_effort to be rejected.")


# GROK 4.20 AND LATER (added 2026-12-25)
EFFORT_MODELS = ["grok-4.7", "grok-4.6", "grok-4.5", "grok-4.3"]
GROK_4_20 = ["grok-4.20-0309-reasoning", "grok-4.20-0309-non-reasoning"]


def _send(model: str, **overrides: Any) -> dict[str, Any]:
    _skip_if_live_disabled()
    payload = build_chat_completion_request(
        system_prompt="Be brief.", user_prompt="Is 391 prime? One sentence.", model=model, stream=True
    )
    payload.update(overrides)
    return send_chat_completion_request(payload, api_key=require_api_key())


@pytest.mark.live
@pytest.mark.parametrize("model", EFFORT_MODELS + GROK_4_20)
def test_grok_default_request_streams_reasoning_and_usage_live(model: str) -> None:
    payload = _send(model)
    assert payload["model"] == model
    assert ADAPTER.output_text(payload) and ADAPTER.finish_reason(payload) == "stop"
    assert ADAPTER.usage(payload).output_tokens
    assert bool(ADAPTER.thinking_blocks(payload)) is ADAPTER.supports_reasoning(model)


@pytest.mark.live
@pytest.mark.parametrize("model", EFFORT_MODELS + GROK_4_20)
def test_grok_accepts_temperature_tools_and_over_max_output_live(model: str) -> None:
    """The stated max (90% of the context window) isn't enforced: max + 1 is accepted."""
    tool = {"type": "function", "function": {"name": "noop", "description": "Does nothing.", "parameters": {"type": "object", "properties": {}}}}
    over = MODEL_DEFAULTS[model]["max_output_tokens"] + 1
    assert _send(model, temperature=0.5, tools=[tool], max_tokens=over)["choices"][0]["finish_reason"]


@pytest.mark.live
@pytest.mark.parametrize(("model", "effort"), [(m, e) for m in EFFORT_MODELS for e in ("low", "medium", "high")])
def test_grok_accepts_reasoning_effort_live(model: str, effort: str) -> None:
    assert ADAPTER.output_text(_send(model, reasoning_effort=effort))


@pytest.mark.live
@pytest.mark.parametrize("model", GROK_4_20)
def test_grok_4_20_rejects_reasoning_effort_live(model: str) -> None:
    with pytest.raises(RuntimeError, match="reasoningEffort"):
        _send(model, reasoning_effort="high")
