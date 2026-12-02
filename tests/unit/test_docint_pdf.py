"""PDF element extractors, OCR engines, chart interpreters and image files, on generated sample files."""

from __future__ import annotations

import io
import json
import subprocess
from pathlib import Path
from typing import NoReturn

import pytest
from fpdf import FPDF
from PIL import Image

import docint_pdf_builders as samples
from kg_poc.adapters.docint.apple_vision import AppleVisionOcr, parse_json
from kg_poc.adapters.docint.ollama_chart import OllamaVisionChart
from kg_poc.adapters.docint.tesseract import TesseractOcr, parse_tsv
from kg_poc.config import Settings
from kg_poc.docint.charts.chain import ChartChain
from kg_poc.docint.charts.ocr_paired import OcrPairedChart
from kg_poc.docint.corpus import CorpusEntry
from kg_poc.docint.model import Block, BlockKind
from kg_poc.docint.ocr.none import NoOcr
from kg_poc.docint.ocr.ports import OcrLine, OcrUnavailableError
from kg_poc.docint.pdf.reader import PdfBlockReader
from kg_poc.docint.pictures import PictureReader
from kg_poc.docint.readers.image import ImageReader
from kg_poc.wiring.docint_ingest import build_docint_pipeline, chart_interpreters_for, ocr_for, pdf_extractors

ROOT = Path(__file__).resolve().parents[2]

CHART_LINES = [
    OcrLine("Spend by region (USD m)", 1.0, (0.23, 0.05, 0.70, 0.12)),
    OcrLine("4.5", 1.0, (0.19, 0.15, 0.25, 0.23)),
    OcrLine("3.0", 0.98, (0.47, 0.35, 0.55, 0.43)),
    OcrLine("1.2", 0.97, (0.77, 0.60, 0.84, 0.67)),
    OcrLine("EU", 1.0, (0.18, 0.88, 0.24, 0.94)),
    OcrLine("US", 1.0, (0.47, 0.88, 0.53, 0.94)),
    OcrLine("APAC", 0.95, (0.76, 0.88, 0.88, 0.94)),
]


def scan_lines(confidence: float = 0.97) -> list[OcrLine]:
    return [
        OcrLine("ADDENDUM 3 TO THE SUPPLY AGREEMENT", confidence, (0.1, 0.125, 0.7, 0.147)),
        OcrLine("Renewal notice must be given 90 days before expiry.", confidence, (0.1, 0.176, 0.8, 0.198)),
        OcrLine("Late notice renews the contract for one year.", confidence, (0.1, 0.2, 0.75, 0.222)),
    ]


class FakeOcr:
    """Answers by picture width: the sample chart is 480 pixels wide and the scan 1240."""

    name = "fake"

    def __init__(self, scan: list[OcrLine] | None = None) -> None:
        self._scan = scan if scan is not None else scan_lines()

    def available(self) -> bool:
        return True

    def read(self, png: bytes) -> list[OcrLine]:
        with Image.open(io.BytesIO(png)) as image:
            return CHART_LINES if image.size[0] == 480 else self._scan


def reader_with(ocr: object) -> PdfBlockReader:
    pictures = PictureReader(ocr, ChartChain([OcrPairedChart()]))  # type: ignore[arg-type]
    return PdfBlockReader(pdf_extractors(pictures))


def kinds(blocks: tuple[Block, ...], kind: BlockKind) -> list[Block]:
    return [b for b in blocks if b.kind is kind]


def test_a_mixed_pdf_gives_text_list_table_chart_scan_and_page_furniture(tmp_path: Path) -> None:
    pdf = samples.build_mixed_pdf(tmp_path / "mixed.pdf", tmp_path)
    result = reader_with(FakeOcr()).read(pdf)
    blocks = result.blocks
    assert [(h.text, h.level, h.page) for h in kinds(blocks, BlockKind.HEADING)] == [
        ("Vendor risk review", 1, 1),
        ("1. Vendors in scope", 2, 1),
        ("2. Spend by vendor", 2, 1),
        ("3. Spend by region", 2, 2),
    ]
    assert (
        kinds(blocks, BlockKind.LIST)[0].text
        == "- ABC Ltd supplies bearings\n- Globex supplies seals\n- Orion supplies sensors"
    )
    (table,) = kinds(blocks, BlockKind.TABLE)
    assert table.rows[0] == ("Vendor", "Region", "Spend", "Risk")
    assert table.rows[3] == ("Orion", "APAC", "1.2", "High")
    assert table.box is not None
    assert {(b.kind, b.text) for b in blocks if b.kind in {BlockKind.HEADER, BlockKind.FOOTER}} == {
        (BlockKind.HEADER, "ACME Vendor Review"),
        (BlockKind.FOOTER, "Confidential - Page 1"),
    }
    (figure,) = kinds(blocks, BlockKind.FIGURE)
    assert figure.points == (("EU", 4.5), ("US", 3.0), ("APAC", 1.2))
    assert figure.page == 2
    assert figure.box is not None
    assert figure.quality == 0.95
    scan = [b for b in blocks if b.page == 3]
    assert [b.parser for b in scan] == ["picture-scan"] * len(scan)
    assert scan[0].text == "ADDENDUM 3 TO THE SUPPLY AGREEMENT"
    assert "90 days before expiry" in scan[1].text
    assert all(b.quality and b.quality > 0.9 for b in scan)
    assert not result.warnings
    texts = [b.text for b in blocks if b.page == 1 and b.kind is BlockKind.PARAGRAPH]
    assert texts[-1].startswith("Orion carries the highest risk")


def test_without_ocr_pictures_and_scans_are_kept_and_reported(tmp_path: Path) -> None:
    pdf = samples.build_mixed_pdf(tmp_path / "mixed.pdf", tmp_path)
    result = reader_with(NoOcr()).read(pdf)
    assert kinds(result.blocks, BlockKind.FIGURE)[0].caption == "Picture 1 on page 2 (not read)"
    assert [b for b in result.blocks if b.page == 3] == []
    assert any("page 3 is a scan and could not be read" in w for w in result.warnings)
    assert any("Picture 1 on page 2" in w for w in result.warnings)


def test_a_weak_scan_is_flagged(tmp_path: Path) -> None:
    pdf = samples.build_mixed_pdf(tmp_path / "mixed.pdf", tmp_path)
    result = reader_with(FakeOcr(scan_lines(0.4))).read(pdf)
    assert any("page 3 is a weak scan (confidence 0.40)" in w for w in result.warnings)
    empty = reader_with(FakeOcr([])).read(pdf)
    assert any("no text was found" in w for w in empty.warnings)


def test_two_columns_are_read_one_after_the_other(tmp_path: Path) -> None:
    pdf = samples.build_two_column_pdf(tmp_path / "two.pdf")
    blocks = reader_with(NoOcr()).read(pdf).blocks
    text = " ".join(b.text for b in blocks if b.kind is BlockKind.PARAGRAPH)
    assert text.index("Left17") < text.index("Right00")
    assert not kinds(blocks, BlockKind.TABLE)


def test_form_fields_are_read_with_their_values(tmp_path: Path) -> None:
    pdf = samples.build_form_pdf(tmp_path / "form.pdf", tmp_path)
    (form,) = kinds(reader_with(NoOcr()).read(pdf).blocks, BlockKind.FORM_FIELD)
    assert form.rows == (("vendor_name", "ABC Ltd"), ("insured", "checked"))


def test_a_table_that_continues_on_the_next_page_is_one_table(tmp_path: Path) -> None:
    pdf = FPDF(format="A4")
    for rows in ((("Item", "Qty", "Price"), ("A", "1", "5")), (("Item", "Qty", "Price"), ("B", "2", "6"))):
        pdf.add_page()
        pdf.set_font("Helvetica", "", 11)
        pdf.ln(40)
        with pdf.table(col_widths=(60, 30, 30)) as table:
            for row in rows:
                r = table.row()
                for cell in row:
                    r.cell(cell)
    path = tmp_path / "t.pdf"
    pdf.output(str(path))
    (found,) = kinds(reader_with(NoOcr()).read(path).blocks, BlockKind.TABLE)
    assert found.rows == (("Item", "Qty", "Price"), ("A", "1", "5"), ("B", "2", "6"))
    assert found.caption == "continues over pages"


def test_a_broken_pdf_and_an_empty_pdf_say_so(tmp_path: Path) -> None:
    bad = tmp_path / "bad.pdf"
    bad.write_bytes(b"%PDF-1.4 not a pdf")
    assert "PDF could not be read" in reader_with(NoOcr()).read(bad).warnings[0]
    blank = FPDF()
    blank.add_page()
    path = tmp_path / "blank.pdf"
    blank.output(str(path))
    assert reader_with(NoOcr()).read(path).warnings == ("the PDF has no text layer and no pictures",)


def test_ocr_output_parsers_and_engine_availability(monkeypatch: pytest.MonkeyPatch) -> None:
    tsv = (
        "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext\n"
        "5\t1\t1\t1\t1\t1\t10\t20\t50\t10\t96.0\tHello\n"
        "5\t1\t1\t1\t1\t2\t70\t20\t50\t10\t90.0\tworld\n"
        "5\t1\t1\t1\t2\t1\t10\t50\t50\t10\t-1\t\n"
        "5\t1\t1\t1\t2\t2\t10\t50\t50\t10\t80.0\tSecond\n"
    )
    lines = parse_tsv(tsv, 200, 100)
    assert [(ln.text, ln.confidence) for ln in lines] == [("Hello world", 0.93), ("Second", 0.8)]
    assert lines[0].box == (0.05, 0.2, 0.6, 0.3)
    vision = parse_json(
        json.dumps(
            [
                {"text": "B", "confidence": 0.9, "left": 0.1, "top": 0.5, "right": 0.2, "bottom": 0.6},
                {"text": "A", "confidence": 0.8, "left": 0.1, "top": 0.1, "right": 0.2, "bottom": 0.2},
                {"text": " ", "confidence": 1, "left": 0, "top": 0, "right": 0, "bottom": 0},
            ]
        )
    )
    assert [ln.text for ln in vision] == ["A", "B"]
    with pytest.raises(OcrUnavailableError, match="unreadable"):
        parse_json("not json")
    assert not TesseractOcr(binary="").available()
    with pytest.raises(OcrUnavailableError, match="not installed"):
        TesseractOcr(binary="").read(b"")
    monkeypatch.setattr("kg_poc.adapters.docint.apple_vision.platform.system", lambda: "Linux")
    assert not AppleVisionOcr().available()
    with pytest.raises(OcrUnavailableError, match="needs a Mac"):
        AppleVisionOcr().read(b"")
    with pytest.raises(OcrUnavailableError, match="no OCR engine"):
        NoOcr().read(b"")


@pytest.mark.parametrize(
    ("compiled", "message"),
    [(False, "did not compile within"), (True, "OCR timed out after")],
)
def test_apple_vision_reports_timeouts_as_unavailable(
    compiled: bool, message: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(AppleVisionOcr, "available", lambda _: True)
    monkeypatch.setattr("kg_poc.adapters.docint.apple_vision.tempfile.gettempdir", lambda: str(tmp_path))
    if compiled:
        monkeypatch.setattr(AppleVisionOcr, "_program", lambda _: tmp_path / "vision-helper")

    def timeout(cmd: list[str], *, timeout: int, **_: object) -> NoReturn:
        raise subprocess.TimeoutExpired(cmd, timeout)

    monkeypatch.setattr("kg_poc.adapters.docint.apple_vision.subprocess.run", timeout)
    with pytest.raises(OcrUnavailableError, match=message):
        AppleVisionOcr().read(b"sample")


def test_the_ocr_engine_follows_the_setting(monkeypatch: pytest.MonkeyPatch) -> None:
    assert ocr_for(Settings(ocr_engine="none")).name == "none"
    assert ocr_for(Settings(ocr_engine="tesseract")).name == "tesseract"
    monkeypatch.setattr("kg_poc.adapters.docint.tesseract.TesseractOcr.available", lambda *_: False)
    monkeypatch.setattr("kg_poc.adapters.docint.apple_vision.AppleVisionOcr.available", lambda *_: False)
    assert ocr_for(Settings(ocr_engine="auto")).name == "none"
    monkeypatch.setattr("kg_poc.adapters.docint.apple_vision.AppleVisionOcr.available", lambda *_: True)
    assert ocr_for(Settings(ocr_engine="auto")).name == "apple-vision"
    monkeypatch.setattr("kg_poc.adapters.docint.tesseract.TesseractOcr.available", lambda *_: True)
    assert ocr_for(Settings(ocr_engine="auto")).name == "apple-vision"  # both present: Apple Vision reads charts better
    assert [c.name for c in chart_interpreters_for(Settings())] == ["ocr-paired"]
    assert [c.name for c in chart_interpreters_for(Settings(vision_model="llava"))] == ["ollama-vision", "ocr-paired"]


def test_ocr_pairing_handles_inline_labels_and_gives_up_on_too_little() -> None:
    pairs = [OcrLine("EU 4.5", 0.9, (0.1, 0.1, 0.3, 0.15)), OcrLine("US: 3.0", 0.8, (0.1, 0.2, 0.3, 0.25))]
    reading = OcrPairedChart().interpret(b"", pairs)
    assert reading is not None
    assert reading.points == (("EU", 4.5), ("US", 3.0))
    assert reading.confidence == 0.8
    assert OcrPairedChart().interpret(b"", [OcrLine("Just a photo", 0.9, (0, 0, 1, 1))]) is None
    side = [
        OcrLine("Rent", 0.9, (0.1, 0.1, 0.2, 0.14)),
        OcrLine("1,200", 0.9, (0.3, 0.1, 0.4, 0.14)),
        OcrLine("Fees", 0.9, (0.1, 0.3, 0.2, 0.34)),
        OcrLine("30%", 0.9, (0.3, 0.3, 0.4, 0.34)),
    ]
    assert OcrPairedChart().interpret(b"", side).points == (("Rent", 1200.0), ("Fees", 30.0))  # type: ignore[union-attr]


def test_a_vision_model_is_checked_against_the_printed_numbers() -> None:
    def answer(points: list[dict[str, object]], is_chart: bool = True) -> dict[str, object]:
        return {"response": json.dumps({"is_chart": is_chart, "title": "Spend", "points": points})}

    good = OllamaVisionChart(
        "http://x", "m", lambda *_: answer([{"label": "EU", "value": 4.5}, {"label": "US", "value": 3.0}])
    )
    reading = good.interpret(b"png", CHART_LINES)
    assert reading is not None
    assert reading.confidence == 0.9
    assert "every number matches" in reading.caption
    unchecked = good.interpret(b"png", [])
    assert unchecked is not None
    assert unchecked.confidence == 0.5
    assert "numbers not checked" in unchecked.caption
    wrong = OllamaVisionChart(
        "http://x", "m", lambda *_: answer([{"label": "EU", "value": 9.9}, {"label": "US", "value": 3.0}])
    )
    assert wrong.interpret(b"png", CHART_LINES).confidence == 0.5  # type: ignore[union-attr]
    no = OllamaVisionChart("http://x", "m", lambda *_: answer([], is_chart=False))
    assert no.interpret(b"png", []) is None

    def down(*_: object) -> dict[str, object]:
        raise OSError("connection refused")

    assert OllamaVisionChart("http://x", "m", down).interpret(b"png", []) is None
    few = OllamaVisionChart("http://x", "m", lambda *_: answer([{"label": "EU", "value": 1}]))
    assert few.interpret(b"png", []) is None
    chain = ChartChain([no, good])
    assert chain.interpret(b"png", CHART_LINES) is not None
    assert ChartChain([]).interpret(b"png", []) is None


def test_image_files_become_a_chart_a_page_of_text_or_a_picture(tmp_path: Path) -> None:
    chart = samples.chart_png(tmp_path / "chart.png")
    scan = samples.scan_png(tmp_path / "scan.png")
    reader = ImageReader(PictureReader(FakeOcr(), ChartChain([OcrPairedChart()])))
    assert reader.read(chart).blocks[0].points == (("EU", 4.5), ("US", 3.0), ("APAC", 1.2))
    page = reader.read(scan)
    assert [b.kind for b in page.blocks] == [BlockKind.PARAGRAPH] * len(page.blocks)
    photo = Image.new("RGB", (100, 100), "gray")
    photo.save(tmp_path / "photo.png")
    quiet = ImageReader(PictureReader(_Silent(), ChartChain([])))
    assert "No text found" in quiet.read(tmp_path / "photo.png").blocks[0].caption
    blind = ImageReader(PictureReader(NoOcr(), ChartChain([])))
    assert blind.read(tmp_path / "photo.png").warnings[0].startswith("image kept as a picture")
    (tmp_path / "bad.png").write_bytes(b"\x89PNG\r\n\x1a\nnot an image")
    assert "could not be opened" in blind.read(tmp_path / "bad.png").warnings[0]


class _Silent:
    name = "silent"

    def available(self) -> bool:
        return True

    def read(self, png: bytes) -> list[OcrLine]:  # noqa: ARG002
        return []


def test_the_pipeline_turns_the_mixed_pdf_into_chunks_with_the_chart_numbers(tmp_path: Path) -> None:
    pdf = samples.build_mixed_pdf(tmp_path / "mixed.pdf", tmp_path)
    pipeline = build_docint_pipeline(ocr=FakeOcr())
    build = pipeline.build([CorpusEntry(pdf, "MIXED", "Vendor risk review")])
    (doc,) = build.documents
    assert doc.doc_type == "pdf"
    assert {"Table", "Figure"} <= {a.kind for a in build.artifacts}
    figure_chunk = next(c for c in build.chunks if c.kind == "figure_summary")
    assert "EU 4.5" in figure_chunk.text
    assert any("Renewal notice must be given 90 days" in c.text for c in build.chunks)
    assert {m for k, m in doc.metadata if k == "footer"} == {"Confidential - Page 1"}


def test_tesseract_reports_a_timeout_as_unavailable(monkeypatch: pytest.MonkeyPatch) -> None:
    png = io.BytesIO()
    Image.new("RGB", (8, 8), "white").save(png, format="PNG")

    def timeout(cmd: list[str], *, timeout: int, **_: object) -> NoReturn:
        raise subprocess.TimeoutExpired(cmd, timeout)

    monkeypatch.setattr("kg_poc.adapters.docint.tesseract.subprocess.run", timeout)
    with pytest.raises(OcrUnavailableError, match="tesseract timed out after"):
        TesseractOcr(binary="/usr/bin/false").read(png.getvalue())
