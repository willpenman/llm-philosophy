"""OpenRouter adapter, offline: request defaults, stream reconstruction, usage, in-flight budget, catalog wiring."""

from __future__ import annotations

from datetime import date
from email.message import Message
import io
import json
import urllib.error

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
    # Pinned to Google's Vertex; never another host, never with our parameters dropped.
    assert payload["provider"] == {
        "only": ["google-vertex"],
        "allow_fallbacks": False,
        "require_parameters": True,
    }
    assert payload["stream"] is True
    assert "temperature" not in payload


@pytest.mark.parametrize(
    ("model", "slug", "max_tokens", "reasoning", "hosts"),
    [
        # Moonshot's own endpoints; max output is the endpoint cap (90% of context)
        ("kimi-k2.6", "moonshotai/kimi-k2.6", 235929, {"enabled": True}, ["moonshotai"]),
        ("kimi-k2.7-code", "moonshotai/kimi-k2.7-code", 235929, {"enabled": True}, ["moonshotai"]),
        ("kimi-k3", "moonshotai/kimi-k3", 943718, {"effort": "max"}, ["moonshotai"]),
        ("kimi-k3.1-pro", "moonshotai/kimi-k3.1-pro", 943718, {"effort": "max"}, ["moonshotai/mxfp4"]),
        # Thinking Machines' NVFP4 weights on third-party hosts; max = 0.99, their highest preset
        ("inkling", "thinkingmachines/inkling", 262144, {"effort": "max"}, ["modal/nvfp4"]),
        ("inkling-small", "thinkingmachines/inkling-small", 262144, {"effort": "max"}, ["deepinfra/fp4"]),
        ("inkling-2-small", "thinkingmachines/inkling-2-small", 943718, {"effort": "max"}, ["deepinfra/fp4"]),
        ("inkling-2-mini", "thinkingmachines/inkling-2-mini", 943718, {"effort": "max"}, ["deepinfra/fp4"]),
    ],
)
def test_kimi_and_inkling_request_defaults(
    model: str, slug: str, max_tokens: int, reasoning: dict, hosts: list[str]
) -> None:
    payload = openrouter.ADAPTER.build_request(
        system_prompt="System.", user_prompt="User.", model=model, options=RunOptions(), stream=True
    )
    assert payload["model"] == slug
    assert payload["max_tokens"] == max_tokens
    assert payload["reasoning"] == reasoning
    assert payload["provider"] == {"only": hosts, "allow_fallbacks": False, "require_parameters": True}
    assert "temperature" not in payload  # Moonshot fixes it at 1.0; provider default elsewhere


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


# IN-FLIGHT SPENDING BUDGET (402 "in_flight_budget_exhausted", seen 2026-12-11)
def test_provider_error_inside_a_200_raises_instead_of_being_stored(monkeypatch: pytest.MonkeyPatch) -> None:
    """Moonshot dropped mid-generation (2026-12-11): HTTP 200, finish_reason "error", partial reasoning, no content."""
    body = {"choices": [{"finish_reason": "error", "error": {"code": 502, "message": "Network connection lost."},
                         "message": {"role": "assistant", "content": None, "reasoning": "The user asks"}}]}
    monkeypatch.setattr(openrouter.urllib.request, "urlopen", lambda request, timeout: _Response(json.dumps(body).encode()))
    with pytest.raises(RuntimeError, match="Network connection lost"):
        openrouter.send_chat_request({"model": "m"}, api_key="k")
    stream = _sse(_chunk({"role": "assistant", "reasoning": "Hm"}), {**_chunk({}, "error"), "choices": [body["choices"][0]]})
    monkeypatch.setattr(openrouter.urllib.request, "urlopen", lambda request, timeout: _Response(stream.getvalue()))
    with pytest.raises(RuntimeError, match="mid-response"):
        openrouter.send_chat_request({"model": "m", "stream": True}, api_key="k")


def test_worst_case_cost_holds_input_plus_full_max_output() -> None:
    request = openrouter.ADAPTER.build_request(
        system_prompt="s" * 300, user_prompt="u" * 600, model=ARGON, options=RunOptions(), stream=True
    )
    assert openrouter.ADAPTER.worst_case_cost(ARGON, request) == pytest.approx((900 / 3 * 4 + 65536 * 20) / 1e6)
    assert openrouter.ADAPTER.worst_case_cost(ARGON, None) == pytest.approx(65536 * 20 / 1e6)


def _budget_error(reason: str, retry_after: str | None = "120") -> urllib.error.HTTPError:
    body = {"error": {"code": 402, "message": "over budget", "metadata": {"reason": reason}}}
    headers = Message()
    if retry_after is not None:
        headers["Retry-After"] = retry_after
    return urllib.error.HTTPError("u", 402, "Payment Required", headers, io.BytesIO(json.dumps(body).encode()))


class _Response(io.BytesIO):
    def __enter__(self) -> "_Response":
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()


def _urlopen_raising(monkeypatch: pytest.MonkeyPatch, errors: list[urllib.error.HTTPError]) -> list[int]:
    calls: list[int] = []

    def urlopen(request, timeout):  # noqa: ANN001
        calls.append(1)
        if errors:
            raise errors.pop(0)
        return _Response(json.dumps({"choices": [{"message": {"content": "ok"}}]}).encode())

    monkeypatch.setattr(openrouter.urllib.request, "urlopen", urlopen)
    return calls


def test_full_in_flight_budget_waits_retry_after_and_resends(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = _urlopen_raising(monkeypatch, [_budget_error("in_flight_budget_exhausted")])
    slept: list[float] = []
    payload = openrouter.send_chat_request({"model": "m"}, api_key="k", sleep=slept.append)
    assert openrouter.extract_output_text(payload) == "ok"
    assert (len(calls), slept) == (2, [120.0])


def test_full_in_flight_budget_gives_up_after_the_retry_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    _urlopen_raising(monkeypatch, [_budget_error("in_flight_budget_exhausted", None) for _ in range(3)])
    slept: list[float] = []
    with pytest.raises(RuntimeError, match="still full after 2 retries"):
        openrouter.send_chat_request({"model": "m"}, api_key="k", budget_retries=2, sleep=slept.append)
    assert slept == [openrouter.DEFAULT_RETRY_AFTER_S] * 2


def test_request_too_big_for_the_budget_is_not_retried(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = _urlopen_raising(monkeypatch, [_budget_error("weight_exceeds_budget")])
    slept: list[float] = []
    with pytest.raises(RuntimeError, match="OpenRouter API error 402"):
        openrouter.send_chat_request({"model": "m"}, api_key="k", sleep=slept.append)
    assert (len(calls), slept) == (1, [])


# CATALOG WIRING
def test_argon_is_stored_and_read_as_a_gemini_model_via_openrouter() -> None:
    assert adapter_for(ARGON).name == "openrouter"
    assert openrouter.ADAPTER.storage(ARGON) == ("gemini", ARGON)
    assert openrouter.ADAPTER.served_by(ARGON, {"provider": "Google"}) == {
        "api": "openrouter",
        "host": "Google",
        "pinned": ["google-vertex"],
    }
    assert adapter_for_record("gemini", "openrouter").name == "openrouter"
    assert adapter_for_record("gemini").name == "gemini"
    assert openrouter.ADAPTER.display_provider("gemini") == "Google (via OpenRouter)"


def test_inkling_and_kimi_are_stored_under_their_makers() -> None:
    assert openrouter.ADAPTER.storage("inkling-2-small") == ("thinkingmachines", "inkling-2-small")
    assert openrouter.ADAPTER.storage("kimi-k3.1-pro") == ("kimi", "kimi-k3.1-pro")
    assert openrouter.ADAPTER.display_provider("thinkingmachines") == "Thinking Machines (via OpenRouter)"
    assert adapter_for_record("thinkingmachines").name == "openrouter"
    # Older kimi records (no served_by) came from Fireworks; new ones say openrouter.
    assert adapter_for_record("kimi").name == "fireworks"
    assert adapter_for_record("kimi", "openrouter").name == "openrouter"


def test_kimi_k2_models_retire_with_moonshots_k2_series() -> None:
    retiring = {s.model for s in retiring_models(date(2026, 12, 11))}
    assert {"kimi-k2.6", "kimi-k2.7-code"} <= retiring
    assert not {"kimi-k3", "kimi-k3.1-pro"} & retiring


def test_model_past_its_shutdown_date_is_unreachable() -> None:
    assert ModelSpec("gemini", "some-model", "Some Model", "openrouter", shutdown_date="2000-01-01").unreachable
    assert not ModelSpec("gemini", "some-model", "Some Model", "openrouter").unreachable


def test_argon_runs_only_on_vertex() -> None:
    # The Gemini API answers this id as Carbon since 2026-12-15, and OpenRouter's reply wouldn't show it.
    assert openrouter.MODELS[ARGON].hosts == ("google-vertex",)


def test_api_key_accepts_either_env_name(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.setenv("OPEN_ROUTER_API_KEY", "k")
    assert openrouter.require_api_key() == "k"
