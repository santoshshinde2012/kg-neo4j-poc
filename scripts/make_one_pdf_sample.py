"""Write the one-PDF sample used by docs/one-pdf-journey.md: examples/one-pdf/input/vendor-review.pdf and its manifest.

Run: uv run python scripts/make_one_pdf_sample.py
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path
from typing import Any

import docint_pdf_builders as pdfs

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "one-pdf"
FOLDER = EXAMPLE / "input"
UPDATE = EXAMPLE / "update"  # version 2: the notice period on page 3 is 60 days, valid from the next month
MANIFEST = {
    "documents": [
        {
            "file": "vendor-review.pdf",
            "key": "VENDOR-REVIEW",
            "title": "Vendor Review",
            "version": "1",
            "valid_from": "2026-11-01",
            "acl": ["group:risk", "group:procurement"],
        }
    ]
}


def _manifest(version: str, valid_from: str) -> dict[str, Any]:
    document = {**MANIFEST["documents"][0], "version": version, "valid_from": valid_from}
    return {"documents": [document]}


def _write(folder: Path, manifest: dict[str, Any], notice_days: int) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        pdfs.build_one_pdf_review(folder / "vendor-review.pdf", Path(tmp), notice_days)
    (folder / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


def main(folder: Path = FOLDER, update: Path = UPDATE) -> None:
    _write(folder, MANIFEST, 90)
    _write(update, _manifest("2", "2026-12-01"), 60)
    print(f"wrote {folder} and {update}")


if __name__ == "__main__":
    main()
