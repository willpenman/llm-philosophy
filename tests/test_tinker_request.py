"""Tinker adapter, offline: Inkling 2 chat-template rendering, request defaults, stream reconstruction, catalog."""

from __future__ import annotations

import io
import json

import pytest

from src.models import adapter_for, adapter_for_record
from src.providers import tinker
from src.providers.base import check_served_model

BASE = "inkling-2-mini-base"


# CHAT TEMPLATE (checked against chat_template.jinja for every effort level on 2026-12-11)
def test_renders_system_effort_then_user() -> None:
    assert tinker.render_inkling2_chat("Sys.", "Puzzle?", "max") == (
        "<|message_system|><|content_text|>Sys.<|end_message|>"
        "<|message_system|><|content_text|>Thinking effort level: 0.99<|end_message|>"
        "<|message_user|><|content_text|>Puzzle?<|end_message|>"
    )


@pytest.mark.parametrize(("effort", "level"), [("none", "0"), ("minimal", "0.1"), ("high", "0.9"), ("xhigh", "0.99")])
def test_effort_levels_print_as_the_template_does(effort: str, level: str) -> None:
    assert f"Thinking effort level: {level}<|end_message|>" in tinker.render_inkling2_chat("S", "U", effort)


def test_parses_system_and_user_back_out() -> None:
    rendered = tinker.render_inkling2_chat("Sys.\n\nMore.", "Line one.\nLine two.", "max")
    assert tinker.parse_inkling2_chat(rendered) == ("Sys.\n\nMore.", "Line one.\nLine two.")


def test_refuses_text_that_would_tokenize_as_a_special_token() -> None:
    with pytest.raises(ValueError, match="special-token"):
        tinker.render_inkling2_chat("S", "Say <|end_message|> now", "max")


# REQUEST DEFAULTS
def test_base_model_request_defaults() -> None:
    seen: list[str] = []

    def encode(text: str) -> list[int]:
        seen.append(text)
        return [1, 2, 3]

    payload = tinker.build_completion_request(system_prompt="S", user_prompt="U", model=BASE, encode=encode)
    assert seen == [tinker.render_inkling2_chat("S", "U", "max")]  # effort as our Inkling 2 Mini runs
    assert payload == {
        "model": "thinkingmachines/Inkling-2-Mini-Base",
        "prompt": [1, 2, 3],  # token IDs: text prompts don't parse special tokens
        "max_tokens": 524288,  # 512K sampling context
        "stop_token_ids": [200006, 199999],  # chat model's end of turn, base model's end of text
        "stream": True,
        "stream_options": {"include_usage": True},
    }


def test_overrides_and_always_streams() -> None:
    payload = tinker.build_completion_request(
        system_prompt="S", user_prompt="U", model=BASE, max_output_tokens=100, temperature=0.5, encode=lambda t: [1]
    )
    assert (payload["max_tokens"], payload["temperature"], payload["stream"]) == (100, 0.5, True)


# STREAM RECONSTRUCTION (shaped like real Tinker events, 2026-12-11)
def _event(text: str, finish: str | None = None, **top: object) -> dict:
    return {
        "id": "oai-1",
        "object": "text_completion",
        "created": 1797049608,
        "model": "thinkingmachines/Inkling-2-Mini-Base",
        "choices": [{"index": 0, "text": text, "finish_reason": finish, "logprobs": None}],
        **top,
    }


def test_reconstructs_text_finish_reason_and_usage() -> None:
    usage = {"prompt_tokens": 31, "completion_tokens": 600, "total_tokens": 631}
    events = [_event(" user"), _event(" message<|end_message|>"), _event(" end", "length"), {**_event("", None), "choices": [], "usage": usage}]
    body = "\n\n".join(f"data: {json.dumps(e)}" for e in events) + "\n\ndata: [DONE]\n\n"
    payload = tinker.reconstruct_stream_payload(list(tinker._iter_sse_events(io.BytesIO(body.encode()))))
    assert payload["choices"] == [
        {"index": 0, "text": " user message<|end_message|> end", "finish_reason": "length", "logprobs": None}
    ]
    assert payload["usage"] == usage
    assert payload["model"] == "thinkingmachines/Inkling-2-Mini-Base"
    tokens = tinker.ADAPTER.usage(payload)
    assert (tokens.input_tokens, tokens.output_tokens) == (31, 600)
    assert tinker.ADAPTER.cost(payload, BASE).total_cost == pytest.approx((31 * 0.15 + 600 * 0.5) / 1e6)
    check_served_model(tinker.ADAPTER, BASE, payload)  # Tinker echoes the Tinker id


# CATALOG WIRING
def test_base_model_runs_on_tinker_and_is_stored_under_thinking_machines() -> None:
    assert adapter_for(BASE).name == "tinker"
    assert tinker.ADAPTER.storage(BASE) == ("thinkingmachines", BASE)
    assert tinker.ADAPTER.display_provider("thinkingmachines") == "Thinking Machines (via Tinker)"
    assert adapter_for_record("thinkingmachines", "tinker").name == "tinker"
    assert tinker.ADAPTER.served_by(BASE, {}) == {"api": "tinker", "host": "Thinking Machines"}


# CHAT MODELS (Inkling 2 Mini / Small, moved from OpenRouter 2026-12-12)
@pytest.mark.parametrize("model", ["inkling-2-mini", "inkling-2-small"])
def test_chat_model_request_defaults(model: str) -> None:
    payload = tinker.ADAPTER.build_request(
        system_prompt="S", user_prompt="U", model=model, options=tinker.RunOptions(), stream=False
    )
    assert payload == {
        "model": tinker.MODELS[model].tinker_id,
        "messages": [{"role": "system", "content": "S"}, {"role": "user", "content": "U"}],
        "max_tokens": 943718,  # as stated in their earlier OpenRouter runs; within Tinker's 1M sampling context
        "reasoning_effort": "max",  # = xhigh = 0.99, the highest
        "stream": True,
        "stream_options": {"include_usage": True},
    }
    assert tinker.ADAPTER.input_text(payload) == ("S", "U")
    assert tinker.ADAPTER.derived_extras(model, payload) == {}
    assert tinker.ADAPTER.supports_reasoning(model)


def test_reconstructs_chat_content_and_reasoning() -> None:
    def chunk(delta: dict, finish: str | None = None, usage: dict | None = None) -> dict:
        return {"id": "oai-2", "object": "chat.completion.chunk", "created": 1797080013,
                "model": "thinkingmachines/Inkling-2-Mini", "usage": usage,
                "choices": [{"index": 0, "delta": {"role": None, "content": None, "reasoning_content": None, **delta},
                             "finish_reason": finish, "logprobs": None}]}
    usage = {"prompt_tokens": 31, "completion_tokens": 191, "total_tokens": 222}
    payload = tinker.reconstruct_stream_payload([
        chunk({"role": "assistant", "reasoning_content": "The user "}),
        chunk({"reasoning_content": "asks."}),
        chunk({"content": "No, 391 = 17 × 23."}),
        chunk({}, "stop", usage),
    ])
    assert payload["object"] == "chat.completion"
    assert payload["choices"][0]["message"] == {
        "role": "assistant", "content": "No, 391 = 17 × 23.", "reasoning_content": "The user asks."
    }
    assert payload["choices"][0]["finish_reason"] == "stop"
    assert payload["usage"] == usage
    assert tinker.ADAPTER.output_text(payload) == "No, 391 = 17 × 23."


def test_inkling_2_runs_on_tinker_but_earlier_records_read_as_openrouter() -> None:
    assert adapter_for("inkling-2-mini").name == "tinker"
    assert adapter_for("inkling-2-small").name == "tinker"
    assert adapter_for_record("thinkingmachines", "openrouter").name == "openrouter"
