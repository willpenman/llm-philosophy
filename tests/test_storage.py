"""Storage invariants, offline."""

from __future__ import annotations

from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
from typing import Any

from src.storage import ResponseStore, condition_key, is_complete_record

RESPONSES_DIR = Path(__file__).resolve().parents[1] / "responses"


def test_parallel_appends_keep_one_record_per_line(tmp_path: Path) -> None:
    # Catch-up finishes many runs at once; on 2026-12-21 records longer than the write buffer
    # ended up sharing a line, because the text and its newline were written separately.
    store = ResponseStore(tmp_path)
    path = tmp_path / "responses.jsonl"
    with ThreadPoolExecutor(max_workers=32) as executor:
        list(executor.map(lambda i: store._append_jsonl(path, {"i": i, "text": "é" * 20_000}), range(400)))
    lines = path.read_text(encoding="utf-8").splitlines()
    assert sorted(json.loads(line)["i"] for line in lines) == list(range(400))


# k: which completion this is under identical input conditions


def _store_response(tmp_path: Path, *, text: str = "Puzzle", completed: bool = True, **meta: Any) -> int | None:
    fields = dict(run_id="r", created_at="2026-12-22T00:00:00+00:00", provider="p", model="m",
                  puzzle_name="fermi", puzzle_version="0.5", special_settings="default") | meta
    path = ResponseStore(tmp_path).record_response(
        **fields, request_payload={"model": "m", "input": text}, response_payload={}, derived={"completed": completed}
    )
    return json.loads(path.read_text(encoding="utf-8").splitlines()[-1])["k"]


def test_k_counts_complete_responses_to_the_same_request(tmp_path: Path) -> None:
    assert _store_response(tmp_path) == 1
    assert _store_response(tmp_path, completed=False) is None  # cut off: not a completion
    assert _store_response(tmp_path) == 2
    assert _store_response(tmp_path, puzzle_version="0.6") == 3  # new label, same text
    assert _store_response(tmp_path, text="Reworded") == 1
    assert _store_response(tmp_path, puzzle_name="deez") == 1
    assert _store_response(tmp_path, puzzle_name="ads") == 1
    assert _store_response(tmp_path, puzzle_name="ficus") == 2  # ads, renamed
    assert _store_response(tmp_path, model="m2") == 1


def test_parallel_responses_get_distinct_k(tmp_path: Path) -> None:
    with ThreadPoolExecutor(max_workers=16) as executor:
        list(executor.map(lambda _: _store_response(tmp_path), range(50)))
    lines = (tmp_path / "p" / "m" / "responses.jsonl").read_text(encoding="utf-8").splitlines()
    assert sorted(json.loads(line)["k"] for line in lines) == list(range(1, 51))


def test_archive_k_values_are_consecutive() -> None:
    # A union merge of two branches that both ran the same request could leave duplicates.
    groups: dict[str, list[int]] = defaultdict(list)
    for path in RESPONSES_DIR.glob("*/*/responses.jsonl"):
        for line in path.read_text(encoding="utf-8").split("\n"):
            if not line.strip():
                continue
            record = json.loads(line)
            if is_complete_record(record):
                groups[condition_key(record)].append(record["k"])
            else:
                assert record["k"] is None, record["run_id"]
    for key, ks in groups.items():
        assert sorted(ks) == list(range(1, len(ks) + 1)), key[:120]
