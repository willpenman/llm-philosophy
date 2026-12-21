"""Storage invariants, offline."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path

from src.storage import ResponseStore


def test_parallel_appends_keep_one_record_per_line(tmp_path: Path) -> None:
    # Catch-up finishes many runs at once; on 2026-12-21 records longer than the write buffer
    # ended up sharing a line, because the text and its newline were written separately.
    store = ResponseStore(tmp_path)
    path = tmp_path / "responses.jsonl"
    with ThreadPoolExecutor(max_workers=32) as executor:
        list(executor.map(lambda i: store._append_jsonl(path, {"i": i, "text": "é" * 20_000}), range(400)))
    lines = path.read_text(encoding="utf-8").splitlines()
    assert sorted(json.loads(line)["i"] for line in lines) == list(range(400))
