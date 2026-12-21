"""A stream that fails partway keeps what arrived, offline: each adapter reads a fake connection that breaks."""

from __future__ import annotations

import json
from pathlib import Path
import types

import pytest

from baselines.prompts import BASELINE_PROMPTS
from scripts import run_baselines as run_baselines_script
from src.batch_runner import find_existing_responses
from src.models import adapter_for
from src.providers.base import PartialResponse
from src.runner import run_puzzle


class _Connection:
    """An HTTP response that yields SSE events, then raises `failure` or just ends."""

    def __init__(self, events: list[dict], failure: Exception | None = None) -> None:
        self._lines = [line for e in events for line in (f"data: {json.dumps(e)}\n".encode(), b"\n")]
        self._failure = failure

    def readline(self) -> bytes:
        if self._lines:
            return self._lines.pop(0)
        if self._failure is not None:
            raise self._failure
        return b""

    def __enter__(self) -> _Connection:
        return self

    def __exit__(self, *args: object) -> None:
        return None


def _claude(model: str = "claude-opus-5-6") -> list[dict]:
    return [
        {"type": "message_start", "message": {"model": model, "content": [], "usage": {"input_tokens": 9, "output_tokens": 1}}},
        {"type": "content_block_start", "index": 0, "content_block": {"type": "text", "text": ""}},
        {"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": "Half an"}},
    ]


LOW_BALANCE = {"type": "error", "error": {"type": "billing_error", "message": "Your credit balance is too low"}}


def _chat(model: str, **delta: str) -> dict:
    return {"model": model, "object": "chat.completion.chunk", "choices": [{"index": 0, "delta": delta, "finish_reason": None}]}


CASES = [
    ("claude-opus-5-6", _claude() + [LOW_BALANCE], None, "credit balance"),
    ("claude-opus-5-6", _claude(), TimeoutError("timed out"), "TimeoutError"),
    ("kimi-k2.6", [_chat("moonshotai/kimi-k2.6", content="Half an"), {"error": {"message": "died"}}], None, "died"),
    ("kimi-k2.6", [_chat("moonshotai/kimi-k2.6", content="Half an")], ConnectionResetError("reset"), "reset"),
]


def _connect(monkeypatch: pytest.MonkeyPatch, *args) -> None:
    monkeypatch.setattr("urllib.request.urlopen", lambda request, timeout: _Connection(*args))


@pytest.mark.parametrize(("model", "events", "failure", "message"), CASES)
def test_mid_stream_failure_stores_what_arrived(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, model: str, events: list[dict], failure, message: str
) -> None:
    _connect(monkeypatch, events, failure)
    with pytest.raises(PartialResponse, match=message):
        run_puzzle(puzzle_name="fermi", model=model, responses_dir=tmp_path, api_key="test", quiet=True)
    (path,) = tmp_path.glob("*/*/responses.jsonl")
    record = json.loads(path.read_text())
    assert adapter_for(model).output_text(record["response"]) == "Half an"
    assert record["derived"]["completed"] is False
    assert message in record["derived"]["error"]
    assert find_existing_responses("fermi", None, tmp_path) == set()


def test_failure_before_any_output_stores_nothing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _connect(monkeypatch, [], TimeoutError("timed out"))
    with pytest.raises(TimeoutError):
        run_puzzle(puzzle_name="fermi", model="claude-opus-5-6", responses_dir=tmp_path, api_key="test", quiet=True)
    assert not list(tmp_path.glob("*/*/responses.jsonl"))


def test_mid_stream_failure_stores_partial_baseline(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _connect(monkeypatch, _claude() + [LOW_BALANCE])
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    monkeypatch.setattr(run_baselines_script, "BASELINES_DIR", tmp_path)
    prompt = BASELINE_PROMPTS[0]
    with pytest.raises(PartialResponse):
        run_baselines_script.run_and_save_baseline(prompt, "claude-opus-5-6", storage_provider="anthropic")
    record = json.loads((tmp_path / "anthropic" / "claude-opus-5-6" / "responses.jsonl").read_text())
    assert record["derived"]["completed"] is False
    assert not run_baselines_script.has_baseline_response("anthropic", "claude-opus-5-6", prompt.name)


OPENAI_EVENTS = [
    {"type": "response.created", "response": {"id": "r", "model": "gpt-5.2-2025-12-11", "status": "in_progress", "output": []}},
    {"type": "response.output_item.done", "output_index": 0, "item": {"type": "reasoning", "summary": [{"type": "summary_text", "text": "Hm"}]}},
    {"type": "response.output_item.added", "output_index": 1, "item": {"type": "message", "role": "assistant", "content": []}},
    {"type": "response.output_text.delta", "output_index": 1, "content_index": 0, "delta": "Half "},
    {"type": "response.output_text.delta", "output_index": 1, "content_index": 0, "delta": "an"},
]


@pytest.mark.parametrize("fails", [True, False])  # an error event, or a stream that just stops
def test_openai_stream_that_ends_early_stores_what_arrived(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fails: bool
) -> None:
    openai_sdk = pytest.importorskip("openai")

    def stream(**kwargs):
        yield from OPENAI_EVENTS
        if fails:
            raise openai_sdk.OpenAIError("Rate limit reached")

    client = types.SimpleNamespace(responses=types.SimpleNamespace(create=stream))
    monkeypatch.setattr(openai_sdk, "OpenAI", lambda **kwargs: client)
    monkeypatch.setattr("src.providers.openai._model_dump", lambda event: event)
    with pytest.raises(RuntimeError, match="Rate limit" if fails else "cut off"):
        run_puzzle(puzzle_name="fermi", model="gpt-5.2-2025-12-11", responses_dir=tmp_path, api_key="test", quiet=True)
    record = json.loads((tmp_path / "openai" / "gpt-5.2-2025-12-11" / "responses.jsonl").read_text())
    assert [i["type"] for i in record["response"]["output"]] == ["reasoning", "message"]
    assert adapter_for("gpt-5.2-2025-12-11").output_text(record["response"]) == "Half an"
    assert record["derived"]["completed"] is False


def test_gemini_stream_that_fails_stores_what_arrived(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    genai = pytest.importorskip("google.genai")
    model = "gemini-3.1-pro-preview"

    class Client:
        def __init__(self, **kwargs) -> None:
            self.models = self

        def __enter__(self):
            return self

        def __exit__(self, *args) -> None:
            return None

        def generate_content_stream(self, **kwargs):
            yield {"model_version": model, "candidates": [{"content": {"role": "model", "parts": [{"text": "Half an"}]}}]}
            raise ConnectionResetError("reset")

    monkeypatch.setattr(genai, "Client", Client)
    monkeypatch.setattr("src.providers.gemini._serialize_response", lambda chunk: chunk)
    with pytest.raises(PartialResponse, match="reset"):
        run_puzzle(puzzle_name="fermi", model=model, responses_dir=tmp_path, api_key="test", quiet=True)
    record = json.loads((tmp_path / "gemini" / model / "responses.jsonl").read_text())
    assert adapter_for(model).output_text(record["response"]) == "Half an"
    assert record["derived"]["completed"] is False
