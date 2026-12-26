"""Runner invariants, offline: what gets recorded where, with the provider send mocked."""

from __future__ import annotations

from datetime import datetime
import json
from pathlib import Path
import threading
import time

import pytest

from baselines.prompts import BASELINE_PROMPTS
from scripts import run_baselines as run_baselines_script
from scripts.run_baselines import run_baseline
from src.batch_runner import find_existing_responses
from src.models import adapter_for
from src import rate_limits
from src.providers import anthropic, gemini, grok, openai, openrouter
from src.providers.base import ServedModelMismatch, TruncatedResponse
from src.runner import run_puzzle
from src.viewer_export import export_baselines

# One model per adapter, with the storage location its records should land in.
CASES = [
    ("gpt-5.2-2025-12-11", "openai", "gpt-5.2-2025-12-11"),
    ("claude-opus-4-7", "anthropic", "claude-opus-4-7"),
    ("gemini-3.1-pro-preview", "gemini", "gemini-3.1-pro-preview"),
    ("grok-4-1-fast-reasoning", "xai", "grok-4-1-fast-reasoning"),
    ("deepseek-v3p2", "deepseek", "deepseek-v3p2"),
]


@pytest.mark.parametrize(("model", "provider_dir", "model_dir"), CASES)
def test_dry_run_records_request_only(tmp_path: Path, model: str, provider_dir: str, model_dir: str) -> None:
    result = run_puzzle(puzzle_name="fermi", model=model, dry_run=True, responses_dir=tmp_path, quiet=True)
    assert result.request_path == tmp_path / provider_dir / model_dir / "requests.jsonl"
    record = json.loads(result.request_path.read_text().splitlines()[-1])
    assert record["provider"] == provider_dir
    assert record["model"] == model_dir
    assert (record["puzzle_id"], record["puzzle_name"]) == (5, "fermi")
    assert record["special_settings"] == "default"
    assert not (tmp_path / provider_dir / model_dir / "responses.jsonl").exists()


def test_run_records_response_and_no_docx(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    payload = {
        "status": "completed",
        "output": [
            {"type": "reasoning", "summary": []},
            {"type": "message", "content": [{"type": "output_text", "text": "An answer."}]},
        ],
        "usage": {"input_tokens": 10, "output_tokens": 30, "output_tokens_details": {"reasoning_tokens": 5}},
    }

    def fake_send(request, **kwargs):
        assert request["reasoning"] == {"effort": "high", "summary": "detailed"}
        assert request["stream"] is True
        return json.loads(json.dumps(payload))

    monkeypatch.setattr(openai, "send_response_request", fake_send)
    result = run_puzzle(
        puzzle_name="fermi", model="gpt-5.2-2025-12-11", responses_dir=tmp_path, api_key="test", quiet=True
    )
    model_dir = tmp_path / "openai" / "gpt-5.2-2025-12-11"
    assert result.output_text == "An answer."
    assert result.response_path == model_dir / "responses.jsonl"
    record = json.loads(result.response_path.read_text())
    assert record["response"] == payload
    assert record["derived"]["model_alias"] == "GPT 5.2"
    assert record["derived"]["price_schedule"]["output"] == 14.0
    assert record["derived"]["served_by"] == {"api": "openai", "host": "openai"}
    assert result.cost is not None and result.cost.total_cost > 0
    assert sorted(p.name for p in model_dir.iterdir()) == ["requests.jsonl", "responses.jsonl"]


def test_redirected_model_is_not_stored(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # Providers retire ids by answering with a newer model; that answer mustn't be filed under ours.
    payload = {
        "model": "gpt-5.5-2026-04-23",
        "output": [{"type": "message", "content": [{"type": "output_text", "text": "Hi."}]}],
    }
    monkeypatch.setattr(openai, "send_response_request", lambda request, **kwargs: payload)
    with pytest.raises(ServedModelMismatch, match="gpt-5.5-2026-04-23"):
        run_puzzle(
            puzzle_name="fermi", model="gpt-5.2-2025-12-11", responses_dir=tmp_path, api_key="test", quiet=True
        )
    assert not (tmp_path / "openai" / "gpt-5.2-2025-12-11" / "responses.jsonl").exists()


def test_cut_off_response_is_stored_as_incomplete_and_rerun(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # A wifi change ended two Fable 5 streams mid-sentence (2026-12-14); they were filed as whole answers.
    partial = {"model": "claude-fable-5", "content": [{"type": "text", "text": "The exact,"}], "stop_reason": None}
    monkeypatch.setattr(
        anthropic, "send_messages_request", lambda request, **kwargs: anthropic.AnthropicResponse(partial, "The exact,")
    )
    with pytest.raises(TruncatedResponse):
        run_puzzle(puzzle_name="fermi", model="claude-fable-5", responses_dir=tmp_path, api_key="test", quiet=True)
    record = json.loads((tmp_path / "anthropic" / "claude-fable-5" / "responses.jsonl").read_text())
    assert record["response"] == partial
    assert record["derived"]["completed"] is False
    assert find_existing_responses(5, None, tmp_path) == set()  # --resume runs it again

    monkeypatch.setattr(anthropic, "send_messages_request", lambda request, **kwargs: _anthropic_reply("claude-fable-5"))
    run_puzzle(puzzle_name="fermi", model="claude-fable-5", responses_dir=tmp_path, api_key="test", quiet=True)
    assert find_existing_responses(5, None, tmp_path) == {("anthropic", "claude-fable-5")}


@pytest.mark.parametrize(
    ("adapter", "payload", "finished"),
    [
        (openai.ADAPTER, {"status": "incomplete"}, True),  # hit max output or a filter: a real answer
        (openai.ADAPTER, {"status": "failed"}, False),
        (openai.ADAPTER, {}, False),
        (anthropic.ADAPTER, {"stop_reason": "refusal", "content": []}, True),
        (gemini.ADAPTER, {"candidates": [{"finish_reason": "MAX_TOKENS"}]}, True),
        (gemini.ADAPTER, {"prompt_feedback": {"block_reason": "SAFETY"}}, True),
        (gemini.ADAPTER, {"candidates": [{"content": {"parts": [{"text": "Hal"}]}}]}, False),
        (grok.ADAPTER, {"choices": [{"finish_reason": "length"}]}, True),
        (grok.ADAPTER, {"choices": [{"finish_reason": None}]}, False),
    ],
)
def test_finish_reason_tells_limits_and_refusals_from_cut_offs(adapter, payload: dict, finished: bool) -> None:
    assert (adapter.finish_reason(payload) is not None) is finished


def _anthropic_reply(model: str) -> anthropic.AnthropicResponse:
    payload = {"model": model, "content": [{"type": "text", "text": "An answer."}], "stop_reason": "end_turn"}
    return anthropic.AnthropicResponse(payload=payload, output_text="An answer.")


def _xai_reply(model: str) -> dict:
    return {"model": model, "choices": [{"message": {"role": "assistant", "content": "An answer."}, "finish_reason": "stop"}]}


@pytest.mark.parametrize(
    ("model", "module", "send_name", "key_env", "reply", "streams"),
    [
        ("claude-fable-5", anthropic, "send_messages_request", "ANTHROPIC_API_KEY", _anthropic_reply, True),
        ("grok-4-1-fast-reasoning", grok, "send_chat_completion_request", "XAI_API_KEY", _xai_reply, True),
    ],
)
def test_baseline_streams_like_puzzle_runs(
    monkeypatch: pytest.MonkeyPatch, model: str, module, send_name: str, key_env: str, reply, streams: bool
) -> None:
    # Non-streamed, a Fable 5 baseline at effort max sent nothing back within the 60s read timeout
    # (2026-12-14), so baselines follow the provider's streaming default like puzzle runs do.
    sent = {}

    def fake_send(request, **kwargs):
        sent["request"] = request
        return reply(model)

    monkeypatch.setenv(key_env, "test")
    monkeypatch.setattr(module, send_name, fake_send)
    output_text, _ = run_baseline(BASELINE_PROMPTS[0], model)
    assert output_text == "An answer."
    assert sent["request"]["stream"] is streams
    assert adapter_for(model).default_stream is streams


def test_baselines_run_in_parallel(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # run_baselines once sent a model's prompts one at a time; now they all start together
    # (rate limits still pace them), so every send must be in flight before any returns.
    arrived = threading.Barrier(len(BASELINE_PROMPTS), timeout=10)

    def fake_send(request, **kwargs):
        arrived.wait()
        return _anthropic_reply("claude-fable-5")

    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    monkeypatch.setattr(anthropic, "send_messages_request", fake_send)
    monkeypatch.setattr(run_baselines_script, "BASELINES_DIR", tmp_path)
    run_baselines_script.run_baselines([("claude-fable-5", None, None)])
    lines = (tmp_path / "anthropic" / "claude-fable-5" / "responses.jsonl").read_text().splitlines()
    records = [json.loads(line) for line in lines]
    assert sorted(record["prompt_name"] for record in records) == sorted(p.name for p in BASELINE_PROMPTS)
    for record in records:  # as much as a puzzle run stores, for the viewer
        assert adapter_for("claude-fable-5").input_text(record["request"])[1] == record["prompt_text"]
        assert set(record["derived"]) == {"timing", "completed", "price_schedule", "model_alias", "served_by"}
    exported = export_baselines(tmp_path, tmp_path)["responses"]
    assert all(run["settings"]["effort"] and run["seconds"] is not None for run in exported)


def test_debug_sse_requires_streaming() -> None:
    with pytest.raises(ValueError, match="streaming"):
        run_puzzle(puzzle_name="fermi", model="grok-3", debug_sse=True, stream=False, quiet=True)


@pytest.mark.parametrize("kind", ["puzzle", "baseline"])
def test_time_taken_leaves_out_rate_limit_waits(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, kind: str) -> None:
    # Both waits: for our own slot, and for OpenRouter's in-flight budget, which it reports by refusing the request.
    model = "kimi-k3"
    slot_wait = budget_wait = 0.3

    class SlowLimiter:
        def acquire(self) -> float:
            time.sleep(slot_wait)
            return slot_wait

        def release(self) -> None:
            pass

    refused = [openrouter._BudgetFull(budget_wait, "full")]

    def send_once(request, **kwargs):
        if refused:
            raise refused.pop()
        return {
            "model": adapter_for(model).api_model(model),
            "choices": [{"message": {"role": "assistant", "content": "An answer."}, "finish_reason": "stop"}],
        }

    monkeypatch.setenv("OPENROUTER_API_KEY", "test")
    monkeypatch.setattr(rate_limits, "limiter_for_model", lambda adapter, model: SlowLimiter())
    monkeypatch.setattr(rate_limits, "spend_limiter_for_model", lambda adapter, model: None)
    monkeypatch.setattr(openrouter, "_send_once", send_once)
    if kind == "puzzle":
        run_puzzle(puzzle_name="fermi", model=model, responses_dir=tmp_path, quiet=True)
    else:
        monkeypatch.setattr(run_baselines_script, "BASELINES_DIR", tmp_path)
        provider = adapter_for(model).storage(model)[0]
        run_baselines_script.run_and_save_baseline(BASELINE_PROMPTS[0], model, storage_provider=provider)
    (path,) = tmp_path.glob("*/*/responses.jsonl")
    timing = json.loads(path.read_text())["derived"]["timing"]
    started, ended = (datetime.fromisoformat(timing[f"request_{end}_at"]) for end in ("started", "completed"))
    assert not refused
    assert 0 <= (ended - started).total_seconds() < min(slot_wait, budget_wait)
