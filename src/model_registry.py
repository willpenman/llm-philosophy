"""The model registry (docs/model_registry.json) and the README landscape table made from it.

The registry covers every notable model, whether or not we can run it. Field meanings: docs/model_release_registry.md.
"""

from __future__ import annotations

from itertools import groupby
import json
from pathlib import Path
import re
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
REGISTRY_PATH = ROOT / "docs" / "model_registry.json"
RESPONSES_DIR = ROOT / "responses"

MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
YEARS = ("2026", "2025", "2024", "2023", "2022")


def load_registry() -> list[dict[str, Any]]:
    return json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))["models"]


def archived_model_ids() -> set[str]:
    """Models with at least one stored response."""
    return {path.parent.name for path in RESPONSES_DIR.glob("*/*/responses.jsonl")}


def _landscape_entry(row: dict[str, Any], *, archived: bool) -> str:
    _, month, *day = row["release_date"].split("-")
    date = " ".join([MONTHS[int(month) - 1], *(str(int(d)) for d in day)])
    text = f"{row['chart_name']}{'*' if row['status'] == 'restricted' else ''} ({date})"
    if row["status"] == "gone":
        text = f"<del>{text}</del>"
    return f"<strong>{text}</strong>" if archived else text


def landscape_tbody(rows: list[dict[str, Any]], archived: set[str]) -> str:
    """The rows of the README's Model landscape table: newest first, a blank line between release dates."""
    lines = ["  <tbody>"]
    charted = [row for row in rows if row["chart_name"]]
    for maker, group in groupby(charted, key=lambda row: row["maker"]):
        models = list(group)
        lines += ["    <tr>", f'      <td valign="top">{maker}</td>']
        for year in YEARS:
            in_year = [row for row in models if row["release_date"].startswith(year)]
            by_date = groupby(in_year, key=lambda row: row["release_date"])
            cell = "<br><br>".join(
                "<br>".join(_landscape_entry(row, archived=row["id"] in archived) for row in same_day)
                for _, same_day in by_date
            )
            lines.append(f'      <td valign="top">{cell}</td>')
        lines.append("    </tr>")
    return "\n".join([*lines, "  </tbody>"])


def with_landscape(readme: str, rows: list[dict[str, Any]], archived: set[str]) -> str:
    """README text with its landscape table regenerated; nothing else changes."""
    updated, count = re.subn(
        r"  <tbody>.*?  </tbody>", lambda _: landscape_tbody(rows, archived), readme, flags=re.DOTALL
    )
    if count != 1:
        raise ValueError(f"Expected one table body in the README, found {count}")
    return updated
