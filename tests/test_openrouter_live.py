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


# ADDED 2026-12-25 (the rest of the registry). One set of checks for all of them.
ADDED_2026_12_25 = [
    "gpt-5.2-codex",
    "gpt-5.1-codex-max",
    "gpt-5.1-codex",
    "gpt-5.1-codex-mini",
    "gpt-4.1-nano",
    "gpt-oss-120b",
    "gpt-oss-20b",
    "claude-sonnet-4-5-20250929",
    "claude-opus-4-1-20250805",
    "gemini-3.7-flash",
    "gemini-3.5-flash",
    "gemini-2.5-flash-lite",
    "deepseek-v4.1-flash-1214",
    "deepseek-v4.1-flash-1017",
    "deepseek-v4.1-flash",
    "deepseek-v4-flash-vision-exp",
    "deepseek-v4-pro",
    "deepseek-v4-flash-ga",
    "deepseek-v4-pro-0424",
    "deepseek-v4-flash",
    "muse-glimmer-1.5",
    "muse-ember-1.1",
    "muse-ember",
    "muse-spark-open",
    "muse-wonder",
    "muse-spark-1.3",
    "muse-glimmer-30b",
    "llama-4-maverick",
    "llama-4-scout",
    "llama-3.2-3b-instruct",
    "llama-3.1-70b-instruct",
    "llama-3.1-8b-instruct",
    "mistral-5-flash",
    "mistral-5-nano",
    "mistral-large-4-0",
    "mistral-medium-3-5",
    "mistral-small-2603",
    "mistral-large-2512",
    "mistral-small-3.1",
    "mistral-small-3",
    "qwen4-35b-a3b",
    "qwen4-max",
    "qwen3.8-2.4t-a95b",
    "qwen3.8-max",
    "qwen3.7-max-2026-05-20",
    "qwen3.6-plus",
    "qwen3.6-35b-a3b",
    "qwen3.5-397b-a17b",
    "qwen3-32b",
    "qwen2.5-vl-72b",
    "qwen2.5-coder-32b-instruct",
    "qwen2.5-72b-instruct",
    "glm-5.4",
    "glm-5.3-flash",
    "glm-5.3",
    "glm-5.2",
    "glm-5.1",
    "glm-5",
    "minimax-m4",
    "minimax-m3.1-flash",
    "minimax-m3",
    "minimax-m2.7",
    "minimax-m2.5",
    "hy4-flash",
    "hy4",
    "nemotron-3.5-super-vl",
    "nemotron-3.5-lightning",
    "nemotron-3-ultra",
    "mimo-v2.6-pro",
    "mimo-v2.6-flash",
]


@pytest.mark.live
@pytest.mark.parametrize("model", ADDED_2026_12_25)
def test_openrouter_added_default_request_live(model: str) -> None:
    """Default request streams an answer that finishes, from the pinned host, having reasoned if it can."""
    payload = _send(model, stream=True)
    choice = payload["choices"][0]
    assert payload["model"] == openrouter.MODELS[model].slug
    assert choice["message"]["content"] and choice["finish_reason"] == "stop"
    if openrouter.ADAPTER.supports_reasoning(model):
        assert payload["usage"]["completion_tokens_details"]["reasoning_tokens"] > 0


@pytest.mark.live
@pytest.mark.parametrize("model", ADDED_2026_12_25)
def test_openrouter_added_accepts_over_stated_max_output_live(model: str) -> None:
    assert _send(model, max_output_tokens=openrouter.MODELS[model].max_output_tokens + 1)["choices"][0]["message"]["content"]


# Their pinned hosts don't take these parameters, so require_parameters finds no endpoint (we never send either).
ADDED_WITHOUT_TEMPERATURE = [
    "gpt-5.2-codex", "gpt-5.1-codex-max", "gpt-5.1-codex", "gpt-5.1-codex-mini", "gemini-3.7-flash", "mistral-5-flash", "mistral-5-nano",
]
ADDED_WITHOUT_TOOLS = ["llama-4-scout", "llama-3.2-3b-instruct", "mistral-small-3", "qwen2.5-vl-72b", "qwen2.5-coder-32b-instruct"]


@pytest.mark.live
@pytest.mark.parametrize("model", ADDED_WITHOUT_TEMPERATURE)
def test_openrouter_added_rejects_temperature_live(model: str) -> None:
    with pytest.raises(RuntimeError, match="No endpoints found that can handle the requested parameters"):
        _send(model, temperature=0.5)


@pytest.mark.live
@pytest.mark.parametrize("model", ADDED_WITHOUT_TOOLS)
def test_openrouter_added_rejects_tools_live(model: str) -> None:
    with pytest.raises(RuntimeError, match="tool use"):
        _send_with_tool(model)


@pytest.mark.live
@pytest.mark.parametrize("model", [m for m in ADDED_2026_12_25 if m not in ADDED_WITHOUT_TEMPERATURE])
def test_openrouter_added_accepts_temperature_live(model: str) -> None:
    assert _send(model, temperature=0.5)["choices"][0]["message"]["content"]


@pytest.mark.live
@pytest.mark.parametrize("model", [m for m in ADDED_2026_12_25 if m not in ADDED_WITHOUT_TOOLS])
def test_openrouter_added_accepts_tools_live(model: str) -> None:
    assert _send_with_tool(model)["choices"][0]["message"]
