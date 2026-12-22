"""The viewer export, offline, over the real archive (docs/viewer_export.md)."""

from __future__ import annotations

from collections import defaultdict
import json
from pathlib import Path
from typing import Any

import pytest

from src.models import ADAPTERS
from src.viewer_export import export, normalize

RESPONSES_DIR = Path(__file__).resolve().parents[1] / "responses"


@pytest.fixture(scope="module")
def exported(tmp_path_factory: pytest.TempPathFactory) -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    out = tmp_path_factory.mktemp("viewer")
    index = export(RESPONSES_DIR, out, source={})
    files = {path.stem: json.loads(path.read_text(encoding="utf-8")) for path in (out / "responses").iterdir()}
    return index, files


def _find(files: dict[str, dict[str, Any]], model: str, puzzle: str, **inference: Any) -> dict[str, Any]:
    (match,) = [
        r for r in files.values()
        if r["model"]["id"] == model and r["puzzle"]["name"] == puzzle
        and all(r["inference"][key] == value for key, value in inference.items())
    ]
    return match


def test_every_stored_response_is_exported_once(exported) -> None:
    index, files = exported
    stored = [
        json.loads(line)["run_id"]
        for path in RESPONSES_DIR.glob("*/*/responses.jsonl")
        for line in path.read_text(encoding="utf-8").split("\n")
        if line.strip()
    ]
    assert sorted(stored) == sorted(files) == sorted(entry["run_id"] for entry in index["responses"])


def test_prompts_and_complete_answers_are_never_empty(exported) -> None:
    # An empty one means a payload shape the readers miss (found this way: an early Fireworks record).
    for run_id, response in exported[1].items():
        assert response["input"]["system"] and response["input"]["user"], run_id
        if response["status"]["kind"] == "complete":
            assert response["answer"]["text"], run_id


def test_run_in_a_condition_is_identified_by_k(exported) -> None:
    groups = defaultdict(list)
    for response in exported[1].values():
        if response["k"] is not None:
            groups[response["condition_id"]].append((response["k"], response["k_total"]))
    for runs in groups.values():
        assert sorted(runs) == [(k, len(runs)) for k in range(1, len(runs) + 1)]


# Statuses


def test_host_that_stops_early_is_named(exported) -> None:
    status = _find(exported[1], "inkling-2-mini", "asymmetry", host="DeepInfra")["status"]
    assert (status["kind"], status["stopped_by"]) == ("length_limit", "host")
    assert "65,536" in status["detail"]


def test_blocked_by_maker_or_host(exported) -> None:
    maker = _find(exported[1], "claude-sonnet-4-6", "sapir-whorf")["status"]
    host = _find(exported[1], "gpt-5-2025-08-07", "sapir-whorf")["status"]
    assert (maker["kind"], maker["stopped_by"]) == ("blocked", "maker")
    assert (host["kind"], host["stopped_by"]) == ("blocked", "host")


def test_cut_off_response_has_no_k(exported) -> None:
    response = _find(exported[1], "claude-fable-5", "eunuch")
    assert (response["status"]["kind"], response["k"], response["k_total"]) == ("cut_off", None, 0)


def test_unknown_finish_reason_stops_the_export() -> None:
    path = RESPONSES_DIR / "anthropic" / "claude-opus-5-6" / "responses.jsonl"
    record = json.loads(path.read_text(encoding="utf-8").split("\n")[0])
    record["response"]["stop_reason"] = "something_new"
    with pytest.raises(ValueError, match="something_new"):
        normalize(record, puzzle_titles={})


# Thinking


@pytest.mark.parametrize(
    ("api", "payload", "form", "text"),
    [
        ("openai", {"output": [{"type": "reasoning", "summary": [{"text": "a"}, {"text": "b"}]}]}, "summary", "a\n\n\nb"),
        ("openai", {"output": [], "usage": {"output_tokens_details": {"reasoning_tokens": 9}}}, "hidden", ""),
        ("anthropic", {"content": [{"type": "thinking", "thinking": "a"}]}, "summary", "a"),
        ("anthropic", {"content": [{"type": "thinking", "thinking": ""}]}, "hidden", ""),
        ("anthropic", {"content": [{"type": "text", "text": "a"}]}, "none", ""),
        ("gemini", {"candidates": [{"content": {"parts": [{"text": "a", "thought": True}, {"text": "b"}]}}]}, "summary", "a"),
        ("fireworks", {"choices": [{"message": {"content": "<think>a</think>b"}}]}, "raw", "a"),
        ("fireworks", {"choices": [{"message": {"content": "b", "reasoning_content": "a"}}]}, "raw", "a"),
        ("openrouter", {"choices": [{"message": {"reasoning": "a", "reasoning_details": [
            {"type": "reasoning.text", "format": "unknown"}]}}]}, "raw", "a"),
        ("openrouter", {"choices": [{"message": {"reasoning": "a", "reasoning_details": [
            {"type": "reasoning.text", "format": "google-gemini-v1"}]}}]}, "summary", "a"),
        ("tinker", {"choices": [{"message": {"content": "b", "reasoning_content": "a"}}]}, "raw", "a"),
        ("tinker", {"choices": [{"text": "b"}]}, "none", ""),
        ("xai", {"model": "grok-4-1-fast-reasoning", "choices": [{"message": {"content": "b"}}]}, "hidden", ""),
    ],
)
def test_thinking_text_and_form(api: str, payload: dict[str, Any], form: str, text: str) -> None:
    thinking = ADAPTERS[api].thinking(payload)
    assert (thinking.form, thinking.text) == (form, text)
