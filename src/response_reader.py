"""Shared helpers for reading and extracting data from stored responses."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from src.providers.base import Thinking
from src.models import adapter_for_record, display_names, release_date, served_by_api
from src.puzzles import current_name
from src.storage import is_complete_record

__all__ = [
    "display_names",
    "served_by_api",
    "release_date",
    "extract_input_text",
    "extract_output_text",
    "extract_thinking",
    "find_response",
    "format_response_plaintext",
]


def extract_input_text(provider: str, request_payload: dict[str, Any], api: str | None = None) -> tuple[str, str]:
    """(system, user) text from a stored request payload; `api` is the record's derived.served_by.api."""
    adapter = adapter_for_record(provider, api)
    return adapter.input_text(request_payload) if adapter is not None else ("", "")


def extract_output_text(provider: str, response_payload: dict[str, Any], api: str | None = None) -> str:
    """Final output text (no reasoning) from a stored response payload; `api` is the record's derived.served_by.api."""
    adapter = adapter_for_record(provider, api)
    return adapter.output_text(response_payload) if adapter is not None else ""


def extract_thinking(provider: str, response_payload: dict[str, Any], api: str | None = None) -> Thinking:
    """Reasoning blocks from a stored response payload, labeled raw / summary / hidden / none."""
    adapter = adapter_for_record(provider, api)
    return adapter.thinking(response_payload) if adapter is not None else Thinking("none")


def find_response(
    responses_dir: Path,
    model: str,
    puzzle_name: str,
) -> dict[str, Any] | None:
    """Find the most recent response for a given model and puzzle, preferring complete ones.

    Searches all provider directories for matching responses.
    Returns the full JSONL record or None if not found.
    """
    matches: list[tuple[str, dict[str, Any]]] = []
    puzzle_name = current_name(puzzle_name)

    for response_path in responses_dir.glob("*/*/responses.jsonl"):
        with response_path.open(encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if not line:
                    continue
                record = json.loads(line)
                record_model = record.get("model")
                record_puzzle = current_name(record.get("puzzle_name"))
                if record_model == model and record_puzzle == puzzle_name:
                    created_at = record.get("created_at", "")
                    matches.append((created_at, record))

    if not matches:
        return None

    # Most recent, but a whole response beats a later one that was cut off in transit
    return max(matches, key=lambda match: (is_complete_record(match[1]), match[0]))[1]


def format_response_plaintext(
    *,
    puzzle_prefix: str,
    display_name: str,
    puzzle_version: str | None,
    model_display: str,
    provider_display: str,
    settings_display: str,
    display_date: str,
    input_text: str,
    output_text: str,
) -> str:
    """Format a response as plaintext for display or LLM consumption."""
    version_suffix = f" (v{puzzle_version})" if puzzle_version else ""

    lines = [
        f"{puzzle_prefix}: {display_name}{version_suffix}",
        f"Model: {model_display} ({provider_display}){settings_display}",
        f"Completed: {display_date}",
        "",
        "---- INPUT ----",
        input_text,
        "",
        f"---- {model_display}'S OUTPUT ----",
        output_text,
    ]
    return "\n".join(lines)
