"""Write the one-PDF sample used by docs/one-pdf-journey.md: examples/one-pdf/input/vendor-review.pdf and its manifest.

Run: uv run python scripts/make_one_pdf_sample.py
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

import docint_pdf_builders as pdfs

FOLDER = Path(__file__).resolve().parents[1] / "examples" / "one-pdf" / "input"
MANIFEST = {
    "documents": [
        {
            "file": "vendor-review.pdf",
            "key": "VENDOR-REVIEW",
            "title": "Vendor Review",
            "version": "1",
            "valid_from": "2026-11-01",
        }
    ]
}


def main(folder: Path = FOLDER) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        pdfs.build_one_pdf_review(folder / "vendor-review.pdf", Path(tmp))
    (folder / "manifest.json").write_text(json.dumps(MANIFEST, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {folder}")


if __name__ == "__main__":
    main()
