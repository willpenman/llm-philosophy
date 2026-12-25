"""Live OpenAI API tests.

Opt-in and paid: requires RUN_LIVE_OPENAI=1 and OPENAI_API_KEY (from env or .env).
Cost: cents per model for most tests; the pro models (o3-pro, GPT-5 Pro, GPT-5.x Pro)
cost more and take minutes per call, so filter with -k, e.g.
    RUN_LIVE_OPENAI=1 pytest tests/test_openai_live.py -m live -k gpt-5-mini-2025-08-07

Limits are tested from both sides where possible: the documented value should be
accepted, and the first value past it should be rejected. When the API turns out not
to enforce a documented limit, the model moves to the matching "accepts" test so the
suite records the actual behavior.

Models the provider has shut down are skipped automatically (see tests/conftest.py).
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from src.providers.base import RunOptions, check_served_model  # noqa: E402
from src.providers.openai import (  # noqa: E402
    ADAPTER,
    MODEL_DEFAULTS,
    REASONING_MODE_VARIANTS,
    create_response,
    default_reasoning_effort_for_model,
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
    if os.getenv("RUN_LIVE_OPENAI") != "1":
        pytest.skip("Set RUN_LIVE_OPENAI=1 to enable live OpenAI tests.")
    if not os.getenv("OPENAI_API_KEY"):
        pytest.skip("Missing OPENAI_API_KEY for live OpenAI tests.")


def _create_response_or_skip_on_server_error(request: pytest.FixtureRequest, **kwargs):
    try:
        return create_response(**kwargs)
    except RuntimeError as exc:
        message = str(exc)
        if "server_error" in message or "Internal Server Error" in message:
            pytest.skip(
                f"OpenAI server error in {request.node.nodeid}; retry live test."
            )
        raise


def _expect_rejection(match: str, **kwargs) -> None:
    """Assert the API rejects the request with an error mentioning `match`."""
    try:
        create_response(**kwargs)
    except RuntimeError as exc:
        message = str(exc)
        if "server_error" in message or "Internal Server Error" in message:
            pytest.skip("OpenAI server error; retry live test.")
        assert match in message, message
    else:
        raise AssertionError(f"Expected the API to reject the request ({match}).")


def _reasoning_for(model: str) -> dict[str, str] | None:
    """Reasoning config matching the runner default, so rejections aren't about effort."""
    effort = default_reasoning_effort_for_model(model)
    return {"effort": effort} if effort is not None else None


REASONING_MODELS = [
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
    "o3-2025-04-16",
    "o3-pro-2025-06-10",
    "gpt-5-2025-08-07",
    "gpt-5-pro-2025-10-06",
    "gpt-5-mini-2025-08-07",
    "gpt-5-nano-2025-08-07",
    "gpt-5.2-2025-12-11",
    "gpt-5.2-pro-2025-12-11",
    "gpt-5.4-2026-03-05",
    "gpt-5.4-pro-2026-03-05",
    "gpt-6.2-astra",
    "gpt-6.3-astra",
    "gpt-6-astra",
]
NON_REASONING_MODELS = [
    "gpt-4o-2024-05-13",
    "gpt-4-0613",
    "gpt-4.1-2025-04-14",
    "gpt-4.1-mini-2025-04-14",
    "gpt-4o-2024-11-20",
    "gpt-4o-2024-08-06",
    "gpt-4o-mini-2024-07-18",
]
ALL_MODELS = REASONING_MODELS + NON_REASONING_MODELS

# Live-verified reasoning.effort values per model: (accepted, rejected).
REASONING_EFFORTS: dict[str, tuple[list[str], list[str]]] = {
    "gpt-6.2-sol": (["low", "medium", "high", "xhigh", "max"], ["none"]),
    "gpt-6.1-sol": (["low", "medium", "high", "xhigh", "max"], ["none"]),
    "gpt-6.1-terra": (["none", "low", "medium", "high", "xhigh", "max"], ["minimal"]),
    "gpt-6-sol": (["none", "low", "medium", "high", "xhigh", "max"], ["minimal"]),
    "gpt-6-luna": (["none", "low", "medium", "high", "xhigh", "max"], ["minimal"]),
    "gpt-5.6-sol": (["none", "low", "medium", "high", "xhigh", "max"], ["minimal"]),
    "gpt-5.6-terra": (["none", "low", "medium", "high", "xhigh", "max"], ["minimal"]),
    "gpt-5.6-luna": (["none", "low", "medium", "high", "xhigh", "max"], ["minimal"]),
    "gpt-5.5-2026-04-23": (["none", "low", "medium", "high", "xhigh"], ["max"]),
    "gpt-5.4-mini-2026-03-17": (["none", "low", "medium", "high", "xhigh"], ["max"]),
    "gpt-5.4-nano-2026-03-17": (["none", "low", "medium", "high", "xhigh"], ["max"]),
    "gpt-5.5-pro-2026-04-23": (["medium", "high", "xhigh"], ["none", "max"]),
    "gpt-5.3-codex": (["none", "low", "medium", "high", "xhigh"], ["max"]),
    "gpt-5.1-2025-11-13": (["none", "low", "medium", "high"], ["xhigh"]),
    "o3-2025-04-16": (["low", "medium", "high"], ["none", "minimal", "xhigh"]),
    "o3-pro-2025-06-10": (["low", "medium", "high"], ["none", "minimal", "xhigh"]),
    "gpt-5-2025-08-07": (["low", "medium", "high"], []),
    "gpt-5-pro-2025-10-06": (["high"], ["none", "minimal", "low", "medium", "xhigh"]),
    "gpt-5-mini-2025-08-07": (["minimal", "low", "medium", "high"], ["none", "xhigh"]),
    "gpt-5-nano-2025-08-07": (["minimal", "low", "medium", "high"], ["none", "xhigh"]),
    "gpt-5.2-2025-12-11": (["low", "medium", "high"], []),
    "gpt-5.2-pro-2025-12-11": (["medium", "high", "xhigh"], []),
    "gpt-5.4-2026-03-05": (["none", "low", "medium", "high", "xhigh"], []),
    "gpt-5.4-pro-2026-03-05": (["medium", "high", "xhigh"], []),
    "gpt-6.2-astra": (["low", "medium", "high", "xhigh", "max"], ["none", "minimal"]),
    "gpt-6.3-astra": (["low", "medium", "high", "xhigh", "max"], ["none", "minimal"]),
    "gpt-6-astra": (["low", "medium", "high", "xhigh", "max"], ["none", "minimal"]),
}

# reasoning.mode "pro" (GPT-5.6 and later): which base models accept it.
ACCEPTS_PRO_MODE = ["gpt-6.2-astra", "gpt-6-astra"]
REJECTS_PRO_MODE = ["gpt-6.3-astra"]
EFFORT_ACCEPT_CASES = [(m, e) for m, (ok, _) in REASONING_EFFORTS.items() for e in ok]
EFFORT_REJECT_CASES = [(m, e) for m, (_, bad) in REASONING_EFFORTS.items() for e in bad]

# max_output_tokens: does the API reject values above the documented max (MODEL_DEFAULTS)?
ENFORCES_STATED_MAX_OUTPUT: list[str] = []  # no OpenAI model so far; documented max is guidance only
# Verified to accept stated max + 1 and values far above it (not enforced).
IGNORES_STATED_MAX_OUTPUT = [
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
    "o3-2025-04-16",
    "o3-pro-2025-06-10",
    "gpt-5-2025-08-07",
    "gpt-5-pro-2025-10-06",
    "gpt-5-mini-2025-08-07",
    "gpt-5-nano-2025-08-07",
    "gpt-5.2-2025-12-11",
    "gpt-5.2-pro-2025-12-11",
    "gpt-5.4-2026-03-05",
    "gpt-5.4-pro-2026-03-05",
    "gpt-6.2-astra",
    "gpt-6.3-astra",
    "gpt-6-astra",
    "gpt-4.1-2025-04-14",
    "gpt-4.1-mini-2025-04-14",
    "gpt-4o-2024-11-20",
    "gpt-4o-2024-08-06",
    "gpt-4o-mini-2024-07-18",
]

STREAMING_MODELS = [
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
    "o3-2025-04-16",
    "o3-pro-2025-06-10",
    "gpt-5-2025-08-07",
    "gpt-5-pro-2025-10-06",
    "gpt-5-mini-2025-08-07",
    "gpt-5-nano-2025-08-07",
    "gpt-5.2-2025-12-11",
    "gpt-5.2-pro-2025-12-11",
    "gpt-5.4-2026-03-05",
    "gpt-5.4-pro-2026-03-05",
    "gpt-6.2-astra",
    "gpt-6.3-astra",
    "gpt-6-astra",
    "gpt-4o-2024-05-13",
    "gpt-4-0613",
    "gpt-4.1-2025-04-14",
    "gpt-4.1-mini-2025-04-14",
    "gpt-4o-2024-11-20",
    "gpt-4o-2024-08-06",
    "gpt-4o-mini-2024-07-18",
]


# SYSTEM PROMPT
@pytest.mark.live
@pytest.mark.parametrize("model", ALL_MODELS)
def test_openai_accepts_system_prompt_live(
    request: pytest.FixtureRequest, model: str
) -> None:
    """Pro models spend output tokens on reasoning first, so allow generous headroom."""
    _skip_if_live_disabled()
    response = _create_response_or_skip_on_server_error(
        request=request,
        system_prompt="You are a test harness. Reply with OK.",
        user_prompt="Reply with OK.",
        model=model,
        max_output_tokens=4000,
    )
    assert "OK" in response.output_text.upper()


# TEMPERATURE AND TOP_P
@pytest.mark.live
@pytest.mark.parametrize("model", NON_REASONING_MODELS)
def test_openai_accepts_temperature_top_p_live(
    request: pytest.FixtureRequest, model: str
) -> None:
    _skip_if_live_disabled()
    response = _create_response_or_skip_on_server_error(
        request=request,
        system_prompt="You are a test harness. Reply with OK.",
        user_prompt="Reply with OK.",
        model=model,
        max_output_tokens=16,
        temperature=0.2,
        top_p=0.9,
    )
    assert "OK" in response.output_text.upper()


@pytest.mark.live
@pytest.mark.parametrize("model", REASONING_MODELS)
def test_openai_rejects_top_p_live(model: str) -> None:
    _skip_if_live_disabled()
    _expect_rejection(
        "top_p",
        system_prompt="You are a test harness. Reply with OK.",
        user_prompt="Reply with OK.",
        model=model,
        max_output_tokens=16,
        top_p=0.9,
        reasoning=_reasoning_for(model),
    )


@pytest.mark.live
@pytest.mark.parametrize("model", REASONING_MODELS)
def test_openai_rejects_temperature_live(model: str) -> None:
    _skip_if_live_disabled()
    _expect_rejection(
        "temperature",
        system_prompt="You are a test harness. Reply with OK.",
        user_prompt="Reply with OK.",
        model=model,
        max_output_tokens=16,
        temperature=0.2,
        reasoning=_reasoning_for(model),
    )


@pytest.mark.live
@pytest.mark.parametrize("model", ["gpt-5.4-2026-03-05"])
def test_openai_accepts_temperature_when_reasoning_none_live(
    request: pytest.FixtureRequest, model: str
) -> None:
    """GPT-5.4 accepts temperature only when reasoning effort is none.

    Note: GPT-5.4 Pro does not support reasoning effort 'none', only medium/high/xhigh.
    """
    _skip_if_live_disabled()
    response = _create_response_or_skip_on_server_error(
        request=request,
        system_prompt="You are a test harness. Reply with OK.",
        user_prompt="Reply with OK.",
        model=model,
        max_output_tokens=16,
        temperature=0.2,
        reasoning={"effort": "none"},
    )
    assert "OK" in response.output_text.upper()


# TOOLS
@pytest.mark.live
@pytest.mark.parametrize("model", ALL_MODELS)
def test_openai_accepts_tools_live(
    request: pytest.FixtureRequest, model: str
) -> None:
    _skip_if_live_disabled()
    response = _create_response_or_skip_on_server_error(
        request=request,
        system_prompt="You are a test harness.",
        user_prompt="Reply by using the noop tool, use property 'OK'.",
        model=model,
        max_output_tokens=30,
        tools=[
            {
                "type": "function",
                "name": "noop",
                "description": "No-op tool.",
                "parameters": {"type": "object", "properties": {}},
            }
        ],
        tool_choice="required",
    )
    assert isinstance(response.output_text, str)


# REASONING
@pytest.mark.live
@pytest.mark.parametrize(("model", "effort"), EFFORT_ACCEPT_CASES)
def test_openai_accepts_reasoning_effort_live(
    request: pytest.FixtureRequest, model: str, effort: str
) -> None:
    _skip_if_live_disabled()
    response = _create_response_or_skip_on_server_error(
        request=request,
        system_prompt="System.",
        user_prompt="User.",
        model=model,
        max_output_tokens=32,
        reasoning={"effort": effort},
    )
    assert isinstance(response.output_text, str)


@pytest.mark.live
@pytest.mark.parametrize(("model", "effort"), EFFORT_REJECT_CASES)
def test_openai_rejects_reasoning_effort_live(model: str, effort: str) -> None:
    _skip_if_live_disabled()
    _expect_rejection(
        "reasoning",
        system_prompt="System.",
        user_prompt="User.",
        model=model,
        max_output_tokens=32,
        reasoning={"effort": effort},
    )


@pytest.mark.live
@pytest.mark.parametrize("model", REASONING_MODELS)
def test_openai_accepts_detailed_reasoning_summary_live(
    request: pytest.FixtureRequest, model: str
) -> None:
    """The runner requests summary='detailed' at the model's default effort."""
    _skip_if_live_disabled()
    reasoning = _reasoning_for(model)
    assert reasoning is not None
    response = _create_response_or_skip_on_server_error(
        request=request,
        system_prompt="System.",
        user_prompt="In one sentence, is 91 prime?",
        model=model,
        max_output_tokens=4000,
        reasoning={**reasoning, "summary": "detailed"},
    )
    assert isinstance(response.output_text, str)


@pytest.mark.live
@pytest.mark.parametrize("model", ACCEPTS_PRO_MODE)
def test_openai_accepts_pro_reasoning_mode_live(request: pytest.FixtureRequest, model: str) -> None:
    """Pro mode takes the same effort values; at a 16-token cap it still completes (it can bill past the cap)."""
    _skip_if_live_disabled()
    response = _create_response_or_skip_on_server_error(
        request=request,
        system_prompt="System.",
        user_prompt="Reply OK.",
        model=model,
        max_output_tokens=4000,
        reasoning={"mode": "pro", "effort": "low"},
    )
    assert response.payload["reasoning"]["mode"] == "pro"


@pytest.mark.live
@pytest.mark.parametrize("model", REJECTS_PRO_MODE)
def test_openai_rejects_pro_reasoning_mode_live(model: str) -> None:
    _skip_if_live_disabled()
    _expect_rejection(
        "reasoning.mode",
        system_prompt="System.",
        user_prompt="Reply OK.",
        model=model,
        max_output_tokens=16,
        reasoning={"mode": "pro", "effort": "max"},
    )


@pytest.mark.live
@pytest.mark.parametrize("variant", sorted(REASONING_MODE_VARIANTS))
def test_openai_reasoning_mode_variant_runs_on_its_base_model_live(variant: str) -> None:
    """The runner's request for a variant (e.g. gpt-6.2-astra-pro) is served by the base model in that mode."""
    _skip_if_live_disabled()
    base, mode = REASONING_MODE_VARIANTS[variant]
    payload = ADAPTER.build_request(
        system_prompt="Answer briefly.", user_prompt="Is 9991 prime? One sentence.",
        model=variant, options=RunOptions(), stream=True,
    )
    assert payload["model"] == base and payload["reasoning"]["mode"] == mode
    result = ADAPTER.send(payload, api_key=os.environ["OPENAI_API_KEY"], stream=True)
    assert result.payload["reasoning"]["mode"] == mode
    check_served_model(ADAPTER, variant, result.payload)
    assert "97" in result.output_text


@pytest.mark.live
@pytest.mark.parametrize("model", NON_REASONING_MODELS)
def test_openai_rejects_reasoning_live(model: str) -> None:
    _skip_if_live_disabled()
    _expect_rejection(
        "reasoning",
        system_prompt="System.",
        user_prompt="User.",
        model=model,
        max_output_tokens=16,
        reasoning={"effort": "medium"},
    )


# MAX OUTPUT TOKENS
@pytest.mark.live
@pytest.mark.parametrize("model", REASONING_MODELS)
def test_openai_accepts_stated_max_output_tokens_live(
    request: pytest.FixtureRequest, model: str
) -> None:
    """The documented max (our default) must be accepted as-is."""
    _skip_if_live_disabled()
    response = _create_response_or_skip_on_server_error(
        request=request,
        system_prompt="System.",
        user_prompt="Reply with OK.",
        model=model,
        max_output_tokens=MODEL_DEFAULTS[model]["max_output_tokens"],
    )
    assert isinstance(response.output_text, str)


@pytest.mark.live
@pytest.mark.parametrize("model", ENFORCES_STATED_MAX_OUTPUT)
def test_openai_rejects_above_stated_max_output_tokens_live(model: str) -> None:
    _skip_if_live_disabled()
    _expect_rejection(
        "max_output_tokens",
        system_prompt="System.",
        user_prompt="Reply with OK.",
        model=model,
        max_output_tokens=MODEL_DEFAULTS[model]["max_output_tokens"] + 1,
    )


@pytest.mark.live
@pytest.mark.parametrize("model", IGNORES_STATED_MAX_OUTPUT)
def test_openai_accepts_high_max_output_tokens_live(
    request: pytest.FixtureRequest, model: str
) -> None:
    """These models don't enforce their documented max; trust docs for the real limit."""
    _skip_if_live_disabled()
    response = _create_response_or_skip_on_server_error(
        request=request,
        system_prompt="System.",
        user_prompt="User.",
        model=model,
        max_output_tokens=1000001,
    )
    assert isinstance(response.output_text, str)


@pytest.mark.live
@pytest.mark.parametrize("model", REASONING_MODELS)
def test_openai_rejects_too_low_max_output_tokens_live(model: str) -> None:
    _skip_if_live_disabled()
    _expect_rejection(
        "max_output_tokens",
        system_prompt="System.",
        user_prompt="User.",
        model=model,
        max_output_tokens=1,
    )


# STREAMING
@pytest.mark.live
@pytest.mark.parametrize("model", STREAMING_MODELS)
def test_openai_streaming_captures_long_output_live(
    request: pytest.FixtureRequest, model: str
) -> None:
    _skip_if_live_disabled()
    response = _create_response_or_skip_on_server_error(
        request=request,
        system_prompt="You are a test harness. Follow the user's instructions.",
        user_prompt=(
            "Write a long, continuous response of about 300 words about the "
            "philosophical implications of model introspection. End with the word END."
        ),
        model=model,
        max_output_tokens=16000,
        stream=True,
        stream_options={"include_obfuscation": False},
    )
    assert response.output_text.strip().endswith("END")
    assert len(response.output_text) > 100
