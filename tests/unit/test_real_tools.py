"""The real OCR, malware and conversion programs, when they are installed. Each test skips when its program is missing.

The other tests never depend on what the machine has installed (``tests/conftest.py`` turns the tools off for them).
"""

from __future__ import annotations

import hashlib
import io
import shutil
import stat
import subprocess
from pathlib import Path

import pytest
from PIL import Image, ImageDraw, ImageFont

from kg_poc.adapters.docint.clamav import ClamAvScanner
from kg_poc.adapters.docint.converters import LibreOfficeConverter
from kg_poc.adapters.docint.tesseract import TesseractOcr
from kg_poc.docint.ports import BlockReader
from kg_poc.docint.readers.docx import DocxReader
from kg_poc.docint.readers.legacy import ConvertedReader
from kg_poc.docint.readers.pptx import PptxReader
from kg_poc.docint.readers.xlsx import XlsxReader

ROOT = Path(__file__).resolve().parents[2]
EICAR = b"X5O!P%@AP[4\\PZX54(P^)7CC)7}$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*"


@pytest.mark.skipif(shutil.which("tesseract") is None, reason="tesseract is not installed")
def test_tesseract_reads_the_words_on_a_rendered_page() -> None:
    page = Image.new("RGB", (700, 140), "white")
    ImageDraw.Draw(page).text((20, 40), "Renewal notice 90 days", fill="black", font=ImageFont.load_default(size=44))
    buffer = io.BytesIO()
    page.save(buffer, format="PNG")
    lines = TesseractOcr().read(buffer.getvalue())
    text = " ".join(line.text for line in lines).lower()
    assert "renewal" in text
    assert "90" in text
    assert all(0 <= line.confidence <= 1 for line in lines)


@pytest.mark.skipif(shutil.which("clamscan") is None, reason="clamscan is not installed")
def test_clamscan_flags_a_file_that_matches_a_signature_and_passes_a_clean_one(tmp_path: Path) -> None:
    # A one-line signature database, so the test needs no freshclam download.
    (tmp_path / "test.hdb").write_text(f"{hashlib.md5(EICAR).hexdigest()}:{len(EICAR)}:Test.Eicar\n")  # noqa: S324
    wrapper = tmp_path / "clamscan-test"
    wrapper.write_text(f'#!/bin/sh\nexec "{shutil.which("clamscan")}" -d "{tmp_path / "test.hdb"}" "$@"\n')
    wrapper.chmod(wrapper.stat().st_mode | stat.S_IEXEC)
    bad, good = tmp_path / "eicar.txt", tmp_path / "clean.txt"
    bad.write_bytes(EICAR)
    good.write_text("a plain contract")
    scanner = ClamAvScanner(program=str(wrapper))
    verdict = scanner.scan(bad)
    assert not verdict.clean
    assert verdict.scanned
    assert "Eicar" in verdict.detail
    assert scanner.scan(good).clean


FLAT_SLIDE = (
    '<?xml version="1.0" encoding="UTF-8"?><office:document '
    'xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" '
    'xmlns:draw="urn:oasis:names:tc:opendocument:xmlns:drawing:1.0" '
    'xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0" '
    'xmlns:presentation="urn:oasis:names:tc:opendocument:xmlns:presentation:1.0" '
    'xmlns:svg="urn:oasis:names:tc:opendocument:xmlns:svg-compatible:1.0" office:version="1.2" '
    'office:mimetype="application/vnd.oasis.opendocument.presentation"><office:body><office:presentation>'
    '<draw:page draw:name="p1"><draw:frame presentation:class="title" svg:x="2cm" svg:y="2cm" svg:width="20cm" '
    'svg:height="3cm"><draw:text-box><text:p>Vendor risk review</text:p></draw:text-box></draw:frame></draw:page>'
    "</office:presentation></office:body></office:document>"
)


def _soffice(source: Path, target: str, out: Path) -> Path:
    subprocess.run(  # noqa: S603
        ["soffice", "--headless", "--convert-to", target, "--outdir", str(out), str(source)],  # noqa: S607
        capture_output=True,
        check=True,
        timeout=180,
    )
    return out / f"{source.stem}.{target}"


@pytest.mark.skipif(shutil.which("soffice") is None, reason="LibreOffice is not installed")
@pytest.mark.parametrize("legacy", ["doc", "xls", "ppt"])
def test_libreoffice_converts_each_legacy_type_and_it_is_read(legacy: str, tmp_path: Path) -> None:
    flow = ROOT / "examples" / "flow" / "input"
    reader: BlockReader
    if legacy == "doc":
        source = _soffice(flow / "acme-supply-agreement-v2.md", "docx", tmp_path)
        reader, expected = DocxReader(), "Acme Supply Agreement"
    elif legacy == "xls":
        source = tmp_path / "vendors.csv"
        source.write_text("Vendor,Spend\nOrion,100\nAcme,50\n")
        reader, expected = XlsxReader(), "Orion"
    else:
        source = tmp_path / "review.fodp"
        source.write_text(FLAT_SLIDE)
        reader, expected = PptxReader(), "Vendor risk review"
    old = _soffice(source, legacy, tmp_path)
    result = ConvertedReader(legacy, reader, [LibreOfficeConverter()]).read(old)
    assert any(expected in block.text for block in result.blocks)
    assert any(f"converted from .{legacy} with libreoffice" in warning for warning in result.warnings)
