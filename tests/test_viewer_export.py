"""The viewer export, offline, over the real archive (docs/viewer_export.md)."""

from __future__ import annotations

from collections import defaultdict
import json
from pathlib import Path
from typing import Any

import pytest

from src.model_registry import load_registry
from src.models import ADAPTERS
from src.providers.base import split_summary
from src.viewer_export import export, export_baselines, normalize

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


def test_puzzle_notes_stay_out(exported) -> None:
    for puzzle in exported[0]["puzzles"]:
        assert set(puzzle) == {"id", "name", "title", "version", "text", "domain", "tags"}


def test_baselines_are_exported_in_the_same_detail_as_puzzles(exported, tmp_path) -> None:
    baselines = export_baselines(RESPONSES_DIR.parent / "baselines" / "responses", tmp_path)
    prompts = {prompt["name"] for prompt in baselines["prompts"]}
    assert {response["prompt"] for response in baselines["responses"]} <= prompts
    puzzle_run = next(iter(exported[1].values()))
    shared = set(puzzle_run) - {"puzzle", "condition_id", "k", "k_total"}
    for response in baselines["responses"]:
        run_id, tokens, cost = response["run_id"], response["tokens"], response["cost_usd"]
        assert set(response) == shared | {"prompt"}, run_id
        for part in ("inference", "status", "tokens", "input", "thinking", "answer"):
            assert set(response[part]) == set(puzzle_run[part]), run_id
        assert response["input"]["system"] and response["input"]["user"], run_id
        assert tokens["input"] and tokens["output"] and cost["total"] >= 0, run_id  # Gemma is free
        if tokens["thinking"] is not None:
            assert tokens["thinking"] + tokens["answer"] == tokens["output"], run_id
        if response["status"]["kind"] == "complete":
            assert response["answer"]["text"], run_id


def test_old_baseline_settings_are_unknown_unless_the_payload_repeats_them(tmp_path) -> None:
    baselines = export_baselines(RESPONSES_DIR.parent / "baselines" / "responses", tmp_path)["responses"]
    by_model = {response["model"]: response for response in baselines if response["created_at"] < "2026-12-25"}
    assert by_model["claude-opus-5-6"]["settings"] is None
    o3 = by_model["o3-2025-04-16"]
    assert (o3["settings"]["effort"], o3["settings"]["max_output_tokens"]) == ("high", 100_000)
    assert o3["seconds"] > 0


# Statuses


def test_every_response_has_a_status(exported) -> None:
    kinds = {response["status"]["kind"] for response in exported[1].values()}
    assert kinds <= {"complete", "length_limit", "blocked", "cut_off"}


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
    response = exported[1]["5d8748e9f0aa482e873c673ac09dbbda"]  # claude-fable-5, eunuch
    assert (response["status"]["kind"], response["k"]) == ("cut_off", None)
    completions = [r for r in exported[1].values() if r["condition_id"] == response["condition_id"] and r["k"]]
    assert response["k_total"] == len(completions)  # later, complete runs; not this one


def test_unknown_finish_reason_stops_the_export() -> None:
    path = RESPONSES_DIR / "anthropic" / "claude-opus-5-6" / "responses.jsonl"
    record = json.loads(path.read_text(encoding="utf-8").split("\n")[0])
    record["response"]["stop_reason"] = "something_new"
    with pytest.raises(ValueError, match="something_new"):
        normalize(record, puzzles={}, registry={row["id"]: row for row in load_registry()})


# Thinking


@pytest.mark.parametrize(
    ("api", "payload", "form", "blocks"),
    [
        ("openai", {"output": [{"type": "reasoning", "summary": [{"text": "a"}, {"text": "b"}]},
            {"type": "reasoning", "summary": []}, {"type": "reasoning", "summary": [{"text": "**C**\n\nc"}]}]},
            "summary", ["a", "b", "", "**C**\n\nc"]),
        ("openai", {"output": [], "usage": {"output_tokens_details": {"reasoning_tokens": 9}}}, "hidden", []),
        ("anthropic", {"content": [{"type": "thinking", "thinking": "a"}]}, "summary", ["a"]),
        ("anthropic", {"content": [{"type": "thinking", "thinking": ""}]}, "hidden", [""]),
        ("anthropic", {"content": [{"type": "text", "text": "a"}]}, "none", []),
        ("gemini", {"candidates": [{"content": {"parts": [{"text": "a", "thought": True}, {"text": "b"}]}}]}, "summary", ["a"]),
        ("fireworks", {"choices": [{"message": {"content": "<think>a</think>b"}}]}, "raw", ["a"]),
        ("fireworks", {"choices": [{"message": {"content": "b", "reasoning_content": "a"}}]}, "raw", ["a"]),
        ("openrouter", {"choices": [{"message": {"reasoning": "a", "reasoning_details": [
            {"type": "reasoning.text", "format": "unknown"}]}}]}, "raw", ["a"]),
        ("openrouter", {"choices": [{"message": {"reasoning": "a", "reasoning_details": [
            {"type": "reasoning.text", "format": "google-gemini-v1"}]}}]}, "summary", ["a"]),
        ("tinker", {"choices": [{"message": {"content": "b", "reasoning_content": "a"}}]}, "raw", ["a"]),
        ("tinker", {"choices": [{"text": "b"}]}, "none", []),
        ("xai", {"model": "grok-4-1-fast-reasoning", "choices": [{"message": {"content": "b"}}]}, "hidden", []),
    ],
)
def test_thinking_blocks_and_form(api: str, payload: dict[str, Any], form: str, blocks: list[str]) -> None:
    thinking = ADAPTERS[api].thinking(payload)
    assert (thinking.form, list(thinking.blocks)) == (form, blocks)


def test_summary_splits_at_headings_even_when_run_together() -> None:
    assert split_summary("**A**\n\none **bold** word.**B b**\n\ntwo") == ["**A**\n\none **bold** word.", "**B b**\n\ntwo"]


# Tokens, cost, text


def test_tokens_and_cost_add_up(exported) -> None:
    for run_id, response in exported[1].items():
        tokens, cost = response["tokens"], response["cost_usd"]
        if tokens["thinking"] is not None and tokens["output"] is not None:
            assert tokens["thinking"] + tokens["answer"] == tokens["output"], run_id
            assert tokens["answer"] >= 0, run_id
            if cost is not None:
                assert cost["input"] + cost["thinking"] + cost["answer"] == pytest.approx(cost["total"], abs=1e-5), run_id


def test_no_answer_is_doubled(exported) -> None:
    for run_id, response in exported[1].items():
        text = response["answer"]["text"]
        half = len(text) // 2
        assert not (len(text) > 1000 and text[:half] == text[half:]), run_id


def test_models_without_responses_are_listed(exported) -> None:
    models = {model["id"]: model for model in exported[0]["models"]}
    assert models["o1-mini"]["response_count"] == 0 and not models["o1-mini"]["supported"]
    assert models["claude-opus-5-6"]["callable"]
    assert sum(model["response_count"] for model in models.values()) == len(exported[1])
