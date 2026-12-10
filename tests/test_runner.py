"""Runner invariants, offline: what gets recorded where, with the provider send mocked."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from src.providers import openai
from src.providers.base import ServedModelMismatch
from src.runner import run_puzzle

# One model per adapter, with the storage location its records should land in.
CASES = [
    ("gpt-5-mini-2025-08-07", "openai", "gpt-5-mini-2025-08-07"),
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
    assert record["puzzle_name"] == "fermi"
    assert record["special_settings"] == "default"
    assert not (tmp_path / provider_dir / model_dir / "responses.jsonl").exists()


def test_run_records_response_and_no_docx(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    payload = {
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
        puzzle_name="fermi", model="gpt-5-mini-2025-08-07", responses_dir=tmp_path, api_key="test", quiet=True
    )
    model_dir = tmp_path / "openai" / "gpt-5-mini-2025-08-07"
    assert result.output_text == "An answer."
    assert result.response_path == model_dir / "responses.jsonl"
    record = json.loads(result.response_path.read_text())
    assert record["response"] == payload
    assert record["derived"]["model_alias"] == "GPT 5 mini"
    assert record["derived"]["price_schedule"]["output"] == 2.0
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
            puzzle_name="fermi", model="gpt-5-mini-2025-08-07", responses_dir=tmp_path, api_key="test", quiet=True
        )
    assert not (tmp_path / "openai" / "gpt-5-mini-2025-08-07" / "responses.jsonl").exists()


def test_debug_sse_requires_streaming() -> None:
    with pytest.raises(ValueError, match="streaming"):
        run_puzzle(puzzle_name="fermi", model="grok-3", debug_sse=True, quiet=True)
