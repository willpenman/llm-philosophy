"""Live OpenRouter API tests.

Opt-in and paid (a cent or two per model): RUN_LIVE_OPENROUTER=1 plus OPENROUTER_API_KEY (or the older
OPEN_ROUTER_API_KEY) in .env. Run one model with -k, e.g.
    RUN_LIVE_OPENROUTER=1 pytest tests/test_openrouter_live.py -m live -k argon
"""

from __future__ import annotations

import os

import pytest

from src.env import load_dotenv
from src.providers import openrouter

PROMPT = "Is 391 prime? Answer in one sentence."


def _key() -> str:
    load_dotenv()
    if os.getenv("RUN_LIVE_OPENROUTER") != "1":
        pytest.skip("Set RUN_LIVE_OPENROUTER=1 to enable live OpenRouter tests.")
    try:
        return openrouter.require_api_key()
    except EnvironmentError:
        pytest.skip("Missing OpenRouter API key for live tests.")


def _send(model: str, *, stream: bool = False, **overrides: object) -> dict:
    payload = openrouter.build_chat_request(
        system_prompt="Be brief.", user_prompt=PROMPT, model=model, stream=stream, **overrides
    )
    return openrouter.send_chat_request(payload, api_key=_key(), timeout_s=600)


# DEFAULT REQUEST: system prompt, max output, reasoning, streaming
@pytest.mark.live
@pytest.mark.parametrize(
    ("model", "host"),
    [
        ("gemini-4-argon", "Google"),
        ("gpt-4o-2024-05-13", "Azure"),
        ("gpt-5-2025-08-07", "Azure"),
        ("gpt-5-mini-2025-08-07", "Azure"),
        ("gpt-5-nano-2025-08-07", "Azure"),
        ("deepseek-v3p2", "Baidu"),
        ("llama-v3p3-70b-instruct", "CoreWeave"),
        ("kimi-k2.6", "Moonshot AI"),
        ("kimi-k2.7-code", "Moonshot AI"),
        ("kimi-k3", "Moonshot AI"),
        ("kimi-k3.1-pro", "Moonshot AI"),
        ("inkling", "Modal"),
        ("inkling-small", "DeepInfra"),
        ("inkling-2-small", "DeepInfra"),
        ("inkling-2-mini", "DeepInfra"),
    ],
)
def test_openrouter_default_request_streams_reasoning_and_usage_live(model: str, host: str) -> None:
    """Default request (documented max output, highest reasoning, pinned host) streams back the answer,
    readable reasoning for reasoning models, and usage, from the pinned host."""
    payload = _send(model, stream=True)
    message = payload["choices"][0]["message"]
    assert payload["model"] == openrouter.MODELS[model].slug
    assert payload["provider"] == host
    assert message["content"]
    if openrouter.ADAPTER.supports_reasoning(model):
        assert message["reasoning"]  # thought summary / reasoning text
        assert payload["usage"]["completion_tokens_details"]["reasoning_tokens"] > 0


# MAX OUTPUT TOKENS (documented max accepted by the default test above)
@pytest.mark.live
@pytest.mark.parametrize(
    ("model", "over_max"),
    [
        ("gemini-4-argon", 65537),
        ("gpt-4o-2024-05-13", 4097),
        ("gpt-5-2025-08-07", 128001),
        ("gpt-5-mini-2025-08-07", 128001),
        ("gpt-5-nano-2025-08-07", 128001),
        ("deepseek-v3p2", 64001),
        ("llama-v3p3-70b-instruct", 8193),
        ("kimi-k2.6", 235930),
        ("kimi-k2.7-code", 235930),
        ("kimi-k3", 943719),
        ("kimi-k3.1-pro", 943719),
        ("inkling", 262145),
        ("inkling-small", 262145),
        ("inkling-2-small", 943719),
        ("inkling-2-mini", 943719),
    ],
)
def test_openrouter_accepts_over_documented_max_output_live(model: str, over_max: int) -> None:
    """Not enforced by any pinned host (2026-12-10); Argon even accepted 1,000,001 and GPT-5 nano on Azure 360,001
    (2026-12-11). We send the documented max."""
    assert _send(model, max_output_tokens=over_max)["choices"][0]["message"]["content"]


# REASONING EFFORT
@pytest.mark.live
@pytest.mark.parametrize(
    ("model", "effort"),
    [
        ("gemini-4-argon", "low"),
        ("gemini-4-argon", "medium"),
        ("gemini-4-argon", "high"),
        ("gemini-4-argon", "xhigh"),
        ("gpt-5-2025-08-07", "minimal"),
        ("gpt-5-2025-08-07", "high"),
        ("gpt-5-2025-08-07", "xhigh"),
        ("gpt-5-mini-2025-08-07", "minimal"),
        ("gpt-5-mini-2025-08-07", "high"),
        ("gpt-5-mini-2025-08-07", "xhigh"),
        ("gpt-5-nano-2025-08-07", "minimal"),
        ("gpt-5-nano-2025-08-07", "high"),
        ("gpt-5-nano-2025-08-07", "xhigh"),
        ("kimi-k3", "low"),
        ("kimi-k3", "high"),
        ("kimi-k3", "max"),
        ("kimi-k3.1-pro", "low"),
        ("kimi-k3.1-pro", "high"),
        ("kimi-k3.1-pro", "max"),
        ("inkling", "minimal"),
        ("inkling", "xhigh"),
        ("inkling", "max"),
        ("inkling-small", "minimal"),
        ("inkling-small", "xhigh"),
        ("inkling-small", "max"),
        ("inkling-2-small", "minimal"),
        ("inkling-2-small", "xhigh"),
        ("inkling-2-small", "max"),
        ("inkling-2-mini", "minimal"),
        ("inkling-2-mini", "xhigh"),
        ("inkling-2-mini", "max"),
    ],
)
def test_openrouter_accepts_reasoning_effort_live(model: str, effort: str) -> None:
    # xhigh is accepted but mapped down to Google's highest thinkingLevel (high), per OpenRouter docs. The GPT-5 models
    # also accept xhigh here (OpenRouter lists high as its top; the OpenAI API rejected xhigh), so we send high.
    assert _send(model, max_output_tokens=4000, reasoning={"effort": effort})["choices"][0]["message"]["content"]


@pytest.mark.live
@pytest.mark.parametrize(
    "model",
    ["gemini-4-argon", "gpt-5-2025-08-07", "gpt-5-mini-2025-08-07", "gpt-5-nano-2025-08-07", "kimi-k2.7-code", "inkling-2-small"],
)
def test_openrouter_rejects_disabling_mandatory_reasoning_live(model: str) -> None:
    with pytest.raises(RuntimeError, match="mandatory"):
        _send(model, max_output_tokens=4000, reasoning={"effort": "none"})


@pytest.mark.live
@pytest.mark.parametrize("model", ["kimi-k2.6", "kimi-k3", "kimi-k3.1-pro", "inkling", "inkling-small", "inkling-2-mini"])
def test_openrouter_reasoning_can_be_turned_off_live(model: str) -> None:
    """These answer with no reasoning at effort none (2026-12-11), even K3 / K3.1 Pro, which Moonshot documents as
    always reasoning. We always send the highest effort (or enabled: true)."""
    payload = _send(model, max_output_tokens=4000, reasoning={"effort": "none"})
    assert payload["choices"][0]["message"]["content"]
    assert not payload["choices"][0]["message"].get("reasoning")


# TEMPERATURE / TOOLS
@pytest.mark.live
@pytest.mark.parametrize(
    "model",
    ["gemini-4-argon", "gpt-4o-2024-05-13", "deepseek-v3p2", "llama-v3p3-70b-instruct", "kimi-k2.6", "kimi-k2.7-code", "kimi-k3", "kimi-k3.1-pro", "inkling", "inkling-small", "inkling-2-small", "inkling-2-mini"],
)
def test_openrouter_accepts_temperature_live(model: str) -> None:
    # Moonshot documents temperature as fixed at 1.0 (other values "return an error"), but its OpenRouter
    # endpoints accept 0.5 (2026-12-11). We never send it.
    assert _send(model, max_output_tokens=4000, temperature=0.5)["choices"][0]["message"]["content"]


@pytest.mark.live
@pytest.mark.parametrize("model", ["gpt-5-2025-08-07", "gpt-5-mini-2025-08-07", "gpt-5-nano-2025-08-07"])
def test_openrouter_pinned_host_rejects_temperature_live(model: str) -> None:
    """Azure's GPT-5 endpoints don't list temperature, so require_parameters finds no host (we never send it)."""
    with pytest.raises(RuntimeError, match="No endpoints found that can handle the requested parameters"):
        _send(model, max_output_tokens=4000, temperature=0.5)


def _send_with_tool(model: str) -> dict:
    payload = openrouter.build_chat_request(
        system_prompt="Be brief.", user_prompt=PROMPT, model=model, max_output_tokens=4000, stream=False
    )
    payload["tools"] = [
        {"type": "function", "function": {"name": "noop", "description": "Does nothing.", "parameters": {"type": "object", "properties": {}}}}
    ]
    return openrouter.send_chat_request(payload, api_key=_key(), timeout_s=600)


@pytest.mark.live
@pytest.mark.parametrize(
    "model",
    [
        "gemini-4-argon",
        "gpt-4o-2024-05-13",
        "gpt-5-2025-08-07",
        "gpt-5-mini-2025-08-07",
        "gpt-5-nano-2025-08-07",
        "llama-v3p3-70b-instruct",
        "kimi-k2.6", "kimi-k2.7-code", "kimi-k3", "kimi-k3.1-pro", "inkling", "inkling-small", "inkling-2-small", "inkling-2-mini",
    ],
)
def test_openrouter_accepts_tools_live(model: str) -> None:
    assert _send_with_tool(model)["choices"][0]["message"]


@pytest.mark.live
@pytest.mark.parametrize("model", ["deepseek-v3p2"])
def test_openrouter_pinned_host_rejects_tools_live(model: str) -> None:
    """Baidu's DeepSeek V3.2 endpoint doesn't support tools (we never send them)."""
    with pytest.raises(RuntimeError, match="tool use"):
        _send_with_tool(model)
