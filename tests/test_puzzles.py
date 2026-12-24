"""Smoke tests for puzzle fixtures."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from src.puzzles import list_puzzle_names, load_all_puzzles, load_puzzle  # noqa: E402
from src.response_reader import find_response
from src.runner import run_puzzle

ROOT = Path(__file__).resolve().parents[1]

# Ids of archived puzzles whose file was removed on purpose. Never reuse one.
RETIRED_PUZZLES: set[int] = set()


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


def test_puzzle_ids_are_unique_and_archived_ones_exist() -> None:
    ids = [puzzle.id for puzzle in load_all_puzzles()]  # raises on a duplicate
    assert not set(ids) & RETIRED_PUZZLES
    for path in (ROOT / "responses").glob("*/*/*.jsonl"):
        for line in path.read_text(encoding="utf-8").split("\n"):
            if line.strip():
                record = json.loads(line)
                assert record["puzzle_id"] in RETIRED_PUZZLES.union(ids), record["run_id"]


def test_renamed_puzzle_keeps_its_responses() -> None:
    record = find_response(ROOT / "responses", "claude-opus-4-6", load_puzzle("ficus").id)
    assert (record["run_id"], record["puzzle_name"]) == ("01dbb314d0364a7f8ef489f92e119171", "ads")


@pytest.mark.parametrize("name", ["panopticon", "1", "001", "001_panopticon"])
def test_puzzle_is_found_by_name_or_id(name: str) -> None:
    assert load_puzzle(name).id == 1


# Ids are checked whenever a puzzle is loaded, so a bad one never gets a request sent


def _write(puzzle_dir: Path, filename: str, puzzle_id: int | None, name: str) -> None:
    id_line = "" if puzzle_id is None else f"PUZZLE_ID = {puzzle_id}\n"
    (puzzle_dir / filename).write_text(f'{id_line}PUZZLE_NAME = "{name}"\nPUZZLE_TEXT = "text"\n')


def test_duplicate_id_stops_a_run_before_anything_is_stored(tmp_path: Path) -> None:
    puzzle_dir, responses_dir = tmp_path / "puzzles", tmp_path / "responses"
    puzzle_dir.mkdir()
    _write(puzzle_dir, "001_a.py", 1, "a")
    _write(puzzle_dir, "001_b.py", 1, "b")
    _write(puzzle_dir, "002_c.py", 2, "c")
    with pytest.raises(ValueError, match="001_a.py.*next free id is 3"):
        run_puzzle(puzzle_name="b", model="claude-opus-5-6", dry_run=True, puzzle_dir=puzzle_dir, responses_dir=responses_dir)
    assert not responses_dir.exists()
    assert load_puzzle("c", puzzle_dir).id == 2  # others still run


def test_unnumbered_or_misnumbered_puzzle_says_what_to_do(tmp_path: Path) -> None:
    _write(tmp_path, "001_a.py", 1, "a")
    _write(tmp_path, "draft.py", None, "draft")
    _write(tmp_path, "003_b.py", 4, "b")
    (tmp_path / "half_written.py").write_text("PUZZLE_TEXT = (")
    assert load_puzzle("a", tmp_path).id == 1
    with pytest.raises(ValueError, match="next free one is 4"):
        load_puzzle("draft", tmp_path)
    with pytest.raises(ValueError, match="should be named 004_b.py"):
        load_puzzle("b", tmp_path)
