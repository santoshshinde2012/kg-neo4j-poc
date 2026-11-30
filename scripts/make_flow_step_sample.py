"""Write the one-page PDF used by the content-extraction step guides: equation, table, chart picture and form fields.

Run: uv run python scripts/make_flow_step_sample.py
"""

from __future__ import annotations

import tempfile
from pathlib import Path

import docint_pdf_builders as pdfs

OUT = Path(__file__).resolve().parents[1] / "examples" / "flow" / "steps" / "page-features.pdf"


def main(out: Path = OUT) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        pdfs.build_page_features_pdf(out, Path(tmp))
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
