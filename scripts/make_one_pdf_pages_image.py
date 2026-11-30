"""Draw the four pages of the one-PDF sample side by side in docs/images/one-pdf/input-pages.png.

Needs `pdftoppm` (brew install poppler). Run: uv run python scripts/make_one_pdf_pages_image.py
"""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parent.parent
PDF = ROOT / "examples" / "one-pdf" / "input" / "vendor-review.pdf"
OUT = ROOT / "docs" / "images" / "one-pdf" / "input-pages.png"
DPI = 70
GAP = 16
BORDER = (203, 213, 225)


def main() -> None:
    exe = shutil.which("pdftoppm")
    if exe is None:
        raise SystemExit("pdftoppm is required (brew install poppler)")
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([exe, "-r", str(DPI), "-png", str(PDF), f"{tmp}/p"], check=True)  # noqa: S603 - fixed argv
        pages = [
            ImageOps.expand(Image.open(p).convert("RGB"), border=1, fill=BORDER)
            for p in sorted(Path(tmp).glob("p-*.png"))
        ]
    width = sum(p.width for p in pages) + GAP * (len(pages) - 1)
    sheet = Image.new("RGB", (width, max(p.height for p in pages)), "white")
    x = 0
    for page in pages:
        sheet.paste(page, (x, 0))
        x += page.width + GAP
    OUT.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(OUT, optimize=True)
    print(f"wrote {OUT.relative_to(ROOT)} ({len(pages)} pages)")


if __name__ == "__main__":
    main()
