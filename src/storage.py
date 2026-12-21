"""Append-only JSONL storage for requests and responses.

Layout: responses/<provider>/<model>/requests.jsonl and responses.jsonl, one record per
run. Records keep the provider payloads verbatim; see docs/spec.md for the schema.
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import re
import threading
from typing import Any

_append_lock = threading.Lock()


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _slugify(value: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9]+", "_", value).strip("_").lower()
    return cleaned or "default"


def normalize_special_settings(value: str | None) -> str:
    if value is None or not str(value).strip():
        return "default"
    if str(value).strip().lower() == "default":
        return "default"
    return _slugify(str(value))


def format_display_date(created_at: str) -> str:
    """e.g. 'Jan 16, 2026' (UTC)."""
    return datetime.fromisoformat(created_at).astimezone(timezone.utc).strftime("%b %d, %Y")


def _base_record(
    *,
    run_id: str,
    created_at: str,
    provider: str,
    model: str,
    puzzle_name: str,
    puzzle_version: str | None,
    special_settings: str,
) -> dict[str, Any]:
    return {
        "run_id": run_id,
        "created_at": created_at,
        "provider": provider,
        "model": model,
        "puzzle_name": puzzle_name,
        "puzzle_version": puzzle_version,
        "special_settings": special_settings,
    }


def is_complete_record(record: dict[str, Any]) -> bool:
    """False for a response cut off in transit. Records without the field (before 2026-12-21) count as complete."""
    return (record.get("derived") or {}).get("completed") is not False


class ResponseStore:
    """Append-only JSONL storage partitioned by provider/model."""

    def __init__(self, base_dir: Path) -> None:
        self.base_dir = base_dir

    def model_dir(self, provider: str, model: str) -> Path:
        return self.base_dir / provider / model

    def _append_jsonl(self, path: Path, record: dict[str, Any]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        line = (json.dumps(record, ensure_ascii=False) + "\n").encode("utf-8")
        with _append_lock, path.open("ab") as handle:  # record and newline in one write; runs finish in parallel
            handle.write(line)

    def record_request(
        self,
        *,
        run_id: str,
        created_at: str,
        provider: str,
        model: str,
        puzzle_name: str,
        puzzle_version: str | None,
        special_settings: str,
        request_payload: dict[str, Any],
    ) -> Path:
        record = _base_record(
            run_id=run_id,
            created_at=created_at,
            provider=provider,
            model=model,
            puzzle_name=puzzle_name,
            puzzle_version=puzzle_version,
            special_settings=special_settings,
        )
        record["request"] = request_payload
        path = self.model_dir(provider, model) / "requests.jsonl"
        self._append_jsonl(path, record)
        return path

    def record_response(
        self,
        *,
        run_id: str,
        created_at: str,
        provider: str,
        model: str,
        puzzle_name: str,
        puzzle_version: str | None,
        special_settings: str,
        request_payload: dict[str, Any],
        response_payload: dict[str, Any],
        derived: dict[str, Any] | None = None,
    ) -> Path:
        record = _base_record(
            run_id=run_id,
            created_at=created_at,
            provider=provider,
            model=model,
            puzzle_name=puzzle_name,
            puzzle_version=puzzle_version,
            special_settings=special_settings,
        )
        record["request"] = request_payload
        record["response"] = response_payload
        if derived:
            record["derived"] = derived
        path = self.model_dir(provider, model) / "responses.jsonl"
        self._append_jsonl(path, record)
        return path
