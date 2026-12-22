"""Export the archive for the viewer site: index.json, responses/<run_id>.json, and baselines.json (docs/viewer_export.md).

    python -m scripts.export_viewer                 # writes tmp/viewer_export/
    python -m scripts.export_viewer --out ../viewer/data

Reads only this repo; makes no API calls.
"""

from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
import subprocess

from src.viewer_export import export, export_baselines

ROOT = Path(__file__).resolve().parents[1]


def _git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()


def main() -> None:
    parser = argparse.ArgumentParser(description="Export the archive for the viewer.")
    parser.add_argument("--out", type=Path, default=ROOT / "tmp" / "viewer_export")
    args = parser.parse_args()
    source = {
        "commit": _git("rev-parse", "HEAD"),
        "uncommitted_changes": bool(_git("status", "--porcelain")),
        "exported_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    index = export(ROOT / "responses", args.out, source=source)
    baselines = export_baselines(ROOT / "baselines" / "responses", args.out)
    responses = index["responses"]
    archived = sum(model["response_count"] > 0 for model in index["models"])
    print(f"Exported {len(responses)} responses from {archived} models ({len(index['models'])} listed) to {args.out}")
    for label, values in (
        ("status", (r["status"]["kind"] for r in responses)),
        ("thinking", (r["thinking"]["form"] for r in responses)),
    ):
        print(f"  {label}: " + ", ".join(f"{name} {count}" for name, count in Counter(values).most_common()))
    print(f"  baselines: {len(baselines['responses'])}")


if __name__ == "__main__":
    main()
