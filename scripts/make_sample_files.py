"""Regenerate the binary sample inputs: a two-page born-digital PDF label and a stand-in scanned PNG.

The PDF's use-rate table continues onto page 2 with a repeated header, and its footnote F1 is printed on page 2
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
HEADER = "| Crop | Pest | Rate | Unit | Timing | Method | Notes |"

PAGE_1 = [
    ("B", "Product D 10 WG label"),
    ("", "Product: Product D 10 WG"),
    ("", "Document: LBL-D, version 1, market M1"),
    ("", "Placeholder label for a proof of concept. It is not a real product and not use advice."),
    ("B", "1. Directions for use"),
    ("", HEADER),
    ("", "| Crop B | Pest C | 0.2 | kg/ha | Early infestation | Foliar spray | |"),
    ("", "| Crop B | Pest C | 0.3 | kg/ha | At planting | Soil drench | F1 |"),
]
PAGE_2 = [
    ("", HEADER),
    ("", "| Crop G | Pest H | 0.25 | kg/ha | Before canopy closure | Foliar spray | F1 |"),
    ("", "F1: Apply once per season only (placeholder)."),
    ("B", "2. Precautions"),
    ("", "Keep away from water bodies and field margins (placeholder)."),
]


def make_pdf(path: Path) -> None:
    pdf = FPDF(orientation="L", format="A4")
    pdf.set_creation_date(datetime(2026, 11, 28, tzinfo=UTC))  # fixed, so the file hash is reproducible
    pdf.set_title("Product D 10 WG placeholder label")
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
    v1 = ROOT / "v1" / "labels"
    make_pdf(v1 / "product-d-label-v1.pdf")
    make_png(v1 / "product-m-label-scan.png")
    for name in ("product-d-label-v1.pdf", "product-m-label-scan.png"):
        shutil.copyfile(v1 / name, ROOT / "v2" / "labels" / name)
    print("wrote sample PDF and PNG into v1 and v2")


if __name__ == "__main__":
    main()
