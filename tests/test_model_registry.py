"""The model registry and the README table built from it, offline."""

from __future__ import annotations

import re

from src.model_registry import ROOT, archived_model_ids, load_registry, with_landscape
from src.models import all_models

ROWS = load_registry()
STATUSES = {"available", "degraded", "limited", "restricted", "gone", "unverified"}


def test_rows_are_well_formed() -> None:
    for key in ("id", "name"):
        values = [row[key] for row in ROWS]
        assert len(values) == len(set(values)), key
    for row in ROWS:
        assert row["status"] in STATUSES and row["kind"] in {"chat", "base"}, row["id"]
        assert re.fullmatch(r"\d{4}-\d\d(-\d\d)?", row["release_date"]), row["id"]
        assert row["maker_end_date"] is None or re.fullmatch(r"\d{4}-\d\d(-\d\d)?", row["maker_end_date"]), row["id"]


def test_gone_means_verified_unreachable() -> None:
    makers_apis = {"OpenAI API", "Claude API", "Gemini API", "xAI API", "Mistral API", "Moonshot API", "DeepSeek API"}
    for row in ROWS:
        checks = row["unreachable_at"]
        if row["status"] != "gone":
            assert checks == [], row["id"]
            continue
        dated = {check["where"] for check in checks if check["checked"]}
        assert "OpenRouter" in dated, row["id"]
        assert dated & (makers_apis | {"Hugging Face hosts"}), row["id"]


def test_registry_agrees_with_the_catalog() -> None:
    rows = {row["id"]: row for row in ROWS}
    for spec in all_models(include_unreachable=True):
        row = rows[spec.model]  # every supported model is listed
        assert row["release_date"] == spec.release_date, spec.model
        if spec.shutdown_date is not None:
            assert row["maker_end_date"] == spec.shutdown_date, spec.model


def test_every_archived_model_is_listed() -> None:
    assert archived_model_ids() <= {row["id"] for row in ROWS}


def test_readme_landscape_is_current() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert readme == with_landscape(readme, ROWS, archived_model_ids()), "run python -m scripts.update_landscape"
