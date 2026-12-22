"""Smoke tests for puzzle fixtures."""

from __future__ import annotations

import json
from pathlib import Path

from src.puzzles import current_name, list_puzzle_names, load_all_puzzles, load_puzzle  # noqa: E402
from src.response_reader import find_response

ROOT = Path(__file__).resolve().parents[1]

# Archived puzzles whose file was removed on purpose. A renamed one belongs in PUZZLE_FORMER_NAMES instead.
RETIRED_PUZZLES: set[str] = set()


def test_list_puzzle_names_includes_panopticon() -> None:
    puzzle_dir = ROOT / "puzzles"
    names = list_puzzle_names(puzzle_dir)
    assert "panopticon" in names
    assert "_system" not in names  # shared system prompt lives beside the puzzles


def test_load_puzzle_smoke() -> None:
    puzzle_dir = ROOT / "puzzles"
    puzzle = load_puzzle("panopticon", puzzle_dir)
    assert puzzle.name == "panopticon"
    assert puzzle.text.strip()


def test_archived_puzzles_exist() -> None:
    names = set(list_puzzle_names()) | RETIRED_PUZZLES
    lost = set()
    for path in (ROOT / "responses").glob("*/*/responses.jsonl"):
        for line in path.read_text(encoding="utf-8").split("\n"):
            if line.strip():
                name = json.loads(line)["puzzle_name"]
                if current_name(name) not in names:
                    lost.add(name)
    assert not lost, f"No puzzle for {sorted(lost)}: if renamed, add the old name to PUZZLE_FORMER_NAMES"


def test_former_names_are_unambiguous() -> None:
    puzzles = list(load_all_puzzles())
    names = [puzzle.name for puzzle in puzzles] + [former for puzzle in puzzles for former in puzzle.former_names]
    assert len(names) == len(set(names))


def test_renamed_puzzle_is_found_by_either_name() -> None:
    assert load_puzzle("ads").name == "ficus"
    run_ids = {find_response(ROOT / "responses", "claude-opus-4-6", name)["run_id"] for name in ("ads", "ficus")}
    assert run_ids == {"01dbb314d0364a7f8ef489f92e119171"}
