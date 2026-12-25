"""Live Tinker API tests (Inkling 2 Mini Base on /completions; Inkling 2 Mini and Small on chat completions).

Opt-in and paid (well under a cent per short request, but see the max-output test): RUN_LIVE_TINKER=1 plus
TINKER_API_KEY in .env. Downloads the model's tokenizer (26 MB) into tmp/tokenizers/ on first use.
    RUN_LIVE_TINKER=1 pytest tests/test_tinker_live.py -m live
Not applicable to the base model on /completions: reasoning settings (the template's effort message is part of
the prompt) and tools (/completions takes none).
"""

from __future__ import annotations

import json
import os
import urllib.request

import pytest

from src.env import load_dotenv
from src.providers import tinker

SYSTEM, USER = "Be brief.", "Is 391 prime? Answer in one sentence."


def _key() -> str:
    load_dotenv()
    if os.getenv("RUN_LIVE_TINKER") != "1":
        pytest.skip("Set RUN_LIVE_TINKER=1 to enable live Tinker tests.")
    try:
        return tinker.require_api_key()
    except EnvironmentError:
        pytest.skip("Missing TINKER_API_KEY for live tests.")


def _payload(model: str, **overrides: object) -> dict:
    return tinker.build_completion_request(system_prompt=SYSTEM, user_prompt=USER, model=model, **overrides)


def _first_event(payload: dict) -> dict:
    """Open the stream and read only the first event: shows a request was accepted without waiting for a
    long generation. (Closing early may not stop server-side sampling; at most max_tokens is billed.)"""
    request = urllib.request.Request(
        tinker.CHAT_URL if "messages" in payload else tinker.DEFAULT_BASE_URL,
        data=json.dumps(payload).encode(),
        headers={"Authorization": f"Bearer {_key()}", "Content-Type": "application/json", "User-Agent": tinker.USER_AGENT},
    )
    with urllib.request.urlopen(request, timeout=300) as response:
        return next(tinker._iter_sse_events(response))


# DEFAULT REQUEST: chat-template prompt as token IDs, streaming, usage
@pytest.mark.live
@pytest.mark.parametrize("model", ["inkling-2-mini-base"])
def test_tinker_streams_text_and_usage_live(model: str) -> None:
    payload = tinker.send_completion_request(_payload(model, max_output_tokens=200), api_key=_key(), timeout_s=600)
    assert payload["model"] == tinker.MODELS[model].tinker_id  # echoes the requested id
    assert tinker.extract_output_text(payload)
    assert payload["usage"]["prompt_tokens"] == 31  # the rendered template, special tokens as single tokens
    assert payload["choices"][0]["finish_reason"] in ("stop", "length")


@pytest.mark.live
@pytest.mark.parametrize("model", ["inkling-2-mini-base"])
def test_tinker_text_prompts_do_not_parse_special_tokens_live(model: str) -> None:
    """Why the adapter sends token IDs: a text prompt's "<|message_system|>" arrives as ordinary characters."""
    payload = _payload(model, max_output_tokens=1)
    payload.update(prompt=tinker.render_inkling2_chat(SYSTEM, USER, "max"), stream=False, return_token_ids=True)
    payload.pop("stream_options")
    sent = tinker.send_completion_request(payload, api_key=_key(), timeout_s=600)
    assert 200002 not in sent["choices"][0]["prompt_token_ids"]  # <|message_system|>
    assert sent["usage"]["prompt_tokens"] > 31


# MAX OUTPUT TOKENS: the 512K sampling context, and past it (not enforced: 524,289 and 1,048,576 accepted)
@pytest.mark.live
@pytest.mark.parametrize(("model", "max_tokens"), [("inkling-2-mini-base", 524288), ("inkling-2-mini-base", 524289)])
def test_tinker_accepts_documented_max_and_over_live(model: str, max_tokens: int) -> None:
    assert _first_event(_payload(model, max_output_tokens=max_tokens))["choices"]


# TEMPERATURE (provider default 1.0 is what we use; never sent)
@pytest.mark.live
@pytest.mark.parametrize("model", ["inkling-2-mini-base"])
def test_tinker_accepts_temperature_live(model: str) -> None:
    payload = tinker.send_completion_request(
        _payload(model, max_output_tokens=50, temperature=0.5), api_key=_key(), timeout_s=600
    )
    assert tinker.extract_output_text(payload)


# CHAT MODELS: default request (documented max, highest effort), reasoning, limits, temperature, tools
CHAT_MODELS = ["inkling-2-mini", "inkling-2-small", "inkling-small"]


def _chat(model: str, **overrides: object) -> dict:
    return tinker.build_chat_request(system_prompt=SYSTEM, user_prompt=USER, model=model, **overrides)


@pytest.mark.live
@pytest.mark.parametrize("model", CHAT_MODELS)
def test_tinker_chat_default_request_streams_reasoning_and_usage_live(model: str) -> None:
    payload = tinker.send_completion_request(_chat(model), api_key=_key(), timeout_s=600)
    message = payload["choices"][0]["message"]
    assert payload["model"] == tinker.MODELS[model].tinker_id
    assert message["content"] and message["reasoning_content"]
    assert payload["usage"]["completion_tokens"] > 0


@pytest.mark.live
@pytest.mark.parametrize("model", CHAT_MODELS)
def test_tinker_chat_accepts_over_max_output_live(model: str) -> None:
    """943,719 is accepted (we send 943,718, as stated in the earlier OpenRouter runs); Tinker samples up to 1M."""
    assert _first_event(_chat(model, max_output_tokens=tinker.MODELS[model].max_output_tokens + 1))["choices"]


@pytest.mark.live
@pytest.mark.parametrize(("model", "effort"), [(m, e) for m in CHAT_MODELS for e in ("none", "minimal", "high", "xhigh", "max", 0.5)])
def test_tinker_chat_accepts_reasoning_effort_live(model: str, effort: object) -> None:
    """Named levels none ... max (xhigh = max = 0.99) and numbers 0.0-0.99; "none" is the lowest level, not off."""
    payload = tinker.send_completion_request(_chat(model, max_output_tokens=4000, reasoning_effort=effort), api_key=_key(), timeout_s=600)
    assert payload["choices"][0]["message"]["content"]


@pytest.mark.live
@pytest.mark.parametrize("model", CHAT_MODELS)
def test_tinker_chat_rejects_effort_past_max_live(model: str) -> None:
    with pytest.raises(RuntimeError, match="400"):
        tinker.send_completion_request(_chat(model, max_output_tokens=4000, reasoning_effort=0.995), api_key=_key(), timeout_s=600)


@pytest.mark.live
@pytest.mark.parametrize("model", CHAT_MODELS)
def test_tinker_chat_accepts_temperature_and_tools_live(model: str) -> None:
    payload = _chat(model, max_output_tokens=4000, temperature=0.5)
    payload["tools"] = [{"type": "function", "function": {"name": "noop", "description": "Does nothing.", "parameters": {"type": "object", "properties": {}}}}]
    assert tinker.send_completion_request(payload, api_key=_key(), timeout_s=600)["choices"][0]["message"]
