"""Regenerate the binary sample inputs: a two-page born-digital PDF manual and a stand-in scanned PNG.

The PDF's cooking-guide table continues onto page 2 with a repeated header, and its footnote F1 is printed on page 2
while it also qualifies a row on page 1. Run: uv run python scripts/make_sample_files.py
"""

from __future__ import annotations

import shutil
import struct
import zlib
from datetime import UTC, datetime
from pathlib import Path

from fpdf import FPDF

ROOT = Path(__file__).resolve().parents[1] / "data" / "datasets"
HEADER = "| Food | Mode | Temperature | Unit | Cook time | Accessory | Notes |"

PAGE_1 = [
    ("B", "Compact Oven 450 user manual"),
    ("", "Appliance: Compact Oven 450"),
    ("", "Document: MAN-450, version 1, region EU"),
    ("", "Made-up manual for a proof of concept. It is not a real appliance."),
    ("B", "1. Cooking guide"),
    ("", HEADER),
    ("", "| Chicken wings | Convection | 210 | \u00b0C | 20 to 25 minutes | Wire rack | |"),
    ("", "| Chicken wings | Convection | 200 | \u00b0C | 25 to 30 minutes | Baking tray | F1 |"),
]
PAGE_2 = [
    ("", HEADER),
    ("", "| Toast | Grill | 230 | \u00b0C | 3 to 4 minutes | Wire rack | F1 |"),
    ("", "F1: Preheat the oven for 5 minutes first."),
    ("B", "2. Safety"),
    ("", "Keep the vents clear and leave 10 cm of space around the oven."),
]


def make_pdf(path: Path) -> None:
    pdf = FPDF(orientation="L", format="A4")
    pdf.set_creation_date(datetime(2026, 11, 28, tzinfo=UTC))  # fixed, so the file hash is reproducible
    pdf.set_title("Compact Oven 450 made-up manual")
    for lines in (PAGE_1, PAGE_2):
        pdf.add_page()
        for style, text in lines:
            pdf.set_font("Courier", style=style, size=10)
            pdf.cell(0, 7, text, new_x="LMARGIN", new_y="NEXT")
    pdf.output(str(path))


def make_png(path: Path, width: int = 8, height: int = 8) -> None:
    raw = b"".join(b"\x00" + b"\xcc\xcc\xcc" * width for _ in range(height))

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    path.write_bytes(
        b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")
    )


def main() -> None:
    v1 = ROOT / "v1" / "manuals"
    make_pdf(v1 / "compact-oven-450-manual-v1.pdf")
    make_png(v1 / "steam-oven-700-manual-scan.png")
    for name in ("compact-oven-450-manual-v1.pdf", "steam-oven-700-manual-scan.png"):
        shutil.copyfile(v1 / name, ROOT / "v2" / "manuals" / name)
    print("wrote sample PDF and PNG into v1 and v2")


if __name__ == "__main__":
    main()
