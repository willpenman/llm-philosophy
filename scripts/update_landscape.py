"""Rewrite the README's Model landscape table from docs/model_registry.json and the archive.

    python -m scripts.update_landscape

Run it after adding a model to the registry, changing one's status, or archiving a model's first response.
"""

from __future__ import annotations

from src.model_registry import ROOT, archived_model_ids, load_registry, with_landscape


def main() -> None:
    path = ROOT / "README.md"
    before = path.read_text(encoding="utf-8")
    after = with_landscape(before, load_registry(), archived_model_ids())
    path.write_text(after, encoding="utf-8")
    print("README landscape updated." if after != before else "README landscape already current.")


if __name__ == "__main__":
    main()
