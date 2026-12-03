"""Builders for sample PDFs and the pictures inside them: a mixed vendor report (text, table, list, chart picture, a
scanned page, header and footer), a two-column page and a fillable form. All output is deterministic."""

from __future__ import annotations

import random
from datetime import UTC, datetime
from pathlib import Path

from fpdf import FPDF
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from pypdf import PdfWriter
from pypdf.generic import ArrayObject, DictionaryObject, FloatObject, IndirectObject, NameObject, TextStringObject

FIXED = datetime(2026, 1, 1, tzinfo=UTC)
SPEND = [("EU", 4.5), ("US", 3.0), ("APAC", 1.2)]
SCAN_LINES = [
    "ADDENDUM 3 TO THE SUPPLY AGREEMENT",
    "Renewal notice must be given 90 days before expiry.",
    "Late notice renews the contract for one year.",
]


def chart_png(path: Path, data: list[tuple[str, float]] = SPEND) -> Path:
    """A bar chart as a picture: value above each bar, category below it."""
    img = Image.new("RGB", (480, 300), "white")
    draw = ImageDraw.Draw(img)
    font = ImageFont.load_default(size=20)
    draw.text((110, 10), "Spend by region (USD m)", fill="black", font=font)
    for i, (label, value) in enumerate(data):
        x = 70 + i * 140
        height = int(value * 40)
        draw.rectangle([x, 250 - height, x + 80, 250], fill=(40, 90, 200))
        draw.text((x + 22, 250 - height - 28), f"{value}", fill="black", font=font)
        draw.text((x + 18, 258), label, fill="black", font=font)
    img.save(path)
    return path


def scan_png(path: Path, lines: list[str] = SCAN_LINES) -> Path:
    """A page of text that looks scanned: slightly rotated, a little blur and noise, no text layer anywhere."""
    page = Image.new("L", (1240, 1754), 250)
    draw = ImageDraw.Draw(page)
    font = ImageFont.load_default(size=38)
    y = 220
    for line in lines:
        draw.text((120, y), line, fill=30, font=font)
        y += 90
    page = page.rotate(0.7, fillcolor=250).filter(ImageFilter.GaussianBlur(0.8))
    rng = random.Random(7)  # noqa: S311 - fixed seed, picture noise only
    pixels = page.load()
    assert pixels is not None
    for _ in range(4000):
        pixels[rng.randrange(1240), rng.randrange(1754)] = rng.randrange(150, 255)
    page.save(path)
    return path


class _Report(FPDF):
    def header(self) -> None:
        if self.page_no() == 3:
            return
        self.set_font("Helvetica", "", 9)
        self.cell(0, 6, "ACME Vendor Review", new_x="LMARGIN", new_y="NEXT")

    def footer(self) -> None:
        if self.page_no() == 3:
            return
        self.set_y(-12)
        self.set_font("Helvetica", "", 9)
        self.cell(0, 6, f"Confidential - Page {self.page_no()}")


def build_mixed_pdf(path: Path, work: Path) -> Path:
    """Page 1 text, list and table; page 2 a chart picture; page 3 a scanned page. Pages 1 and 2 have header and footer."""
    chart = chart_png(work / "chart.png")
    scan = scan_png(work / "scan.png")
    pdf = _Report(format="A4")
    pdf.set_creation_date(FIXED)
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 20)
    pdf.cell(0, 12, "Vendor risk review", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 11)
    pdf.multi_cell(0, 6, "This review covers the three vendors under the supply agreement. Spend is in USD millions.")
    pdf.ln(2)
    pdf.set_font("Helvetica", "B", 14)
    pdf.cell(0, 9, "1. Vendors in scope", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 11)
    for item in ("ABC Ltd supplies bearings", "Globex supplies seals", "Orion supplies sensors"):
        pdf.cell(0, 6, f"- {item}", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)
    pdf.set_font("Helvetica", "B", 14)
    pdf.cell(0, 9, "2. Spend by vendor", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 11)
    with pdf.table(col_widths=(60, 30, 30, 40)) as table:
        for row in (
            ("Vendor", "Region", "Spend", "Risk"),
            ("ABC Ltd", "EU", "4.5", "Low"),
            ("Globex", "US", "3.0", "Medium"),
            ("Orion", "APAC", "1.2", "High"),
        ):
            r = table.row()
            for cell in row:
                r.cell(cell)
    pdf.ln(4)
    pdf.multi_cell(0, 6, "Orion carries the highest risk because it is a single source for sensors.")
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 14)
    pdf.cell(0, 9, "3. Spend by region", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 11)
    pdf.multi_cell(0, 6, "Figure 1 shows the spend in each region. Europe is the largest.")
    pdf.image(str(chart), x=30, y=60, w=120)
    pdf.add_page()
    pdf.image(str(scan), x=0, y=0, w=210, h=297)
    pdf.output(str(path))
    return path


def build_two_column_pdf(path: Path) -> Path:
    pdf = FPDF(format="A4")
    pdf.set_creation_date(FIXED)
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 10, "Two column notice", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 11)
    with pdf.text_columns(ncols=2, text_align="L") as cols:
        cols.write(" ".join(f"Left{i:02d} text for the first column." for i in range(18)))
        cols.new_column()
        cols.write(" ".join(f"Right{i:02d} text for the second column." for i in range(18)))
    pdf.output(str(path))
    return path


def _add_form_fields(base: Path, path: Path, fields: tuple[tuple[str, str, str], ...], top: int = 700) -> Path:
    """Copy ``base`` to ``path`` with one widget per (name, kind, value) field, 30 points apart from ``top`` down."""
    writer = PdfWriter(clone_from=str(base))
    refs: list[IndirectObject] = []
    for name, kind, value in fields:
        widget = DictionaryObject(
            {
                NameObject("/Type"): NameObject("/Annot"),
                NameObject("/Subtype"): NameObject("/Widget"),
                NameObject("/FT"): NameObject(kind),
                NameObject("/T"): TextStringObject(name),
                NameObject("/V"): NameObject(value) if kind == "/Btn" else TextStringObject(value),
                NameObject("/Rect"): ArrayObject(
                    [FloatObject(x) for x in (50, top - 30 * len(refs), 250, top + 20 - 30 * len(refs))]
                ),
            }
        )
        refs.append(writer._add_object(widget))
    writer.pages[0][NameObject("/Annots")] = ArrayObject(refs)
    writer._root_object[NameObject("/AcroForm")] = DictionaryObject({NameObject("/Fields"): ArrayObject(refs)})
    with path.open("wb") as handle:
        writer.write(handle)
    return path


def build_form_pdf(path: Path, work: Path) -> Path:
    """A one-page onboarding form with a text field and a checked box."""
    base = work / "form-base.pdf"
    pdf = FPDF(format="A4")
    pdf.set_creation_date(FIXED)
    pdf.add_page()
    pdf.set_font("Helvetica", "", 12)
    pdf.cell(0, 10, "Vendor onboarding form", new_x="LMARGIN", new_y="NEXT")
    pdf.output(str(base))
    return _add_form_fields(base, path, (("vendor_name", "/Tx", "ABC Ltd"), ("insured", "/Btn", "/Yes")))


def build_page_features_pdf(path: Path, work: Path) -> Path:
    """One page with an equation line, a table, a chart picture and two form fields, to show each extraction box."""
    base = work / "features-base.pdf"
    chart = chart_png(work / "features-chart.png")
    pdf = FPDF(format="A4")
    pdf.set_creation_date(FIXED)
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 18)
    pdf.cell(0, 11, "Vendor scoring page", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 11)
    pdf.multi_cell(0, 6, "Each vendor gets a score from spend and incidents.")
    pdf.ln(1)
    pdf.cell(0, 8, "score = 0.6 * spend + 0.4 * incidents", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)
    with pdf.table(col_widths=(60, 30, 30, 40)) as table:
        for row in (
            ("Vendor", "Region", "Spend", "Risk"),
            ("ABC Ltd", "EU", "4.5", "Low"),
            ("Orion", "APAC", "1.2", "High"),
        ):
            r = table.row()
            for cell in row:
                r.cell(cell)
    pdf.image(str(chart), x=30, y=80, w=100)
    pdf.output(str(base))
    return _add_form_fields(base, path, (("vendor_name", "/Tx", "Orion"), ("reviewed", "/Btn", "/Yes")), top=300)


class _JourneyReport(FPDF):
    """The header and footer of the one-PDF sample; the scanned last page has neither."""

    last_page = 4

    def header(self) -> None:
        if self.page_no() == self.last_page:
            return
        self.set_font("Helvetica", "", 9)
        self.cell(0, 6, "ACME Vendor Review", new_x="LMARGIN", new_y="NEXT")

    def footer(self) -> None:
        if self.page_no() == self.last_page:
            return
        self.set_y(-12)
        self.set_font("Helvetica", "", 9)
        self.cell(0, 6, f"Confidential - Page {self.page_no()}")


def _vector_chart(pdf: FPDF, x: float, y: float, data: list[tuple[str, float]]) -> None:
    """A bar chart drawn with PDF rectangles and text, not a picture."""
    pdf.set_fill_color(40, 90, 200)
    pdf.set_font("Helvetica", "", 10)
    for i, (label, value) in enumerate(data):
        left = x + i * 35
        height = value * 8
        pdf.rect(left, y + 40 - height, 20, height, style="F")
        pdf.text(left + 5, y + 40 - height - 2, f"{value}")
        pdf.text(left + 3, y + 46, label)


def _page_one(pdf: FPDF) -> None:
    """Heading, paragraph, list, table with a caption, a footnote marker, the footnote and a link."""
    pdf.set_font("Helvetica", "B", 20)
    pdf.cell(0, 12, "Vendor risk review", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 11)
    pdf.multi_cell(0, 6, "This review covers the three vendors under the supply agreement. Spend is in USD millions.")
    pdf.ln(2)
    pdf.set_font("Helvetica", "B", 14)
    pdf.cell(0, 9, "1. Vendors in scope", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 11)
    for item in ("ABC Ltd supplies bearings", "Globex supplies seals", "Orion Ltd supplies sensors"):
        pdf.cell(0, 6, f"- {item}", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)
    pdf.set_font("Helvetica", "B", 14)
    pdf.cell(0, 9, "2. Spend by vendor", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 11)
    with pdf.table(col_widths=(60, 30, 30, 40)) as table:
        for row in (
            ("Vendor", "Region", "Spend", "Risk"),
            ("ABC Ltd", "EU", "4.5", "Low"),
            ("Globex", "US", "3.0", "Medium"),
            ("Orion Ltd", "APAC", "1.2", "High"),
        ):
            r = table.row()
            for cell in row:
                r.cell(cell)
    pdf.ln(1)
    pdf.set_font("Helvetica", "I", 9)
    pdf.cell(0, 6, "Table 1. Spend and risk by vendor.", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)
    pdf.set_font("Helvetica", "", 11)
    pdf.write(6, "Orion Ltd carries the highest risk because it is a single source for sensors.\u00b9 ")
    pdf.write(6, "The notice terms are in the ")
    pdf.write(6, "supply agreement", link="https://example.com/acme-supply-agreement")
    pdf.set_y(-32)
    pdf.set_font("Helvetica", "", 8)
    pdf.cell(0, 5, "\u00b9 Orion Ltd is written Orion Limited in older contracts.", new_x="LMARGIN", new_y="NEXT")


def _page_two(pdf: FPDF, chart: Path) -> None:
    """A heading, a chart picture with its caption, a chart drawn as shapes, and an equation line."""
    pdf.set_font("Helvetica", "B", 14)
    pdf.cell(0, 9, "3. Spend by region", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 11)
    pdf.multi_cell(0, 6, "Figure 1 shows the spend in each region. Europe is the largest.")
    pdf.image(str(chart), x=30, y=50, w=100)
    pdf.set_xy(10, 112)
    pdf.set_font("Helvetica", "I", 9)
    pdf.cell(0, 6, "Figure 1. Spend by region (USD m).", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 11)
    pdf.set_xy(10, 125)
    pdf.multi_cell(0, 6, "Figure 2 draws the same numbers as shapes and text, not as a picture.")
    _vector_chart(pdf, 30, 140, SPEND)
    pdf.set_xy(10, 200)
    pdf.set_font("Helvetica", "B", 14)
    pdf.cell(0, 9, "4. Scoring", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 11)
    pdf.multi_cell(0, 6, "Each vendor gets a score from spend and incidents.", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 8, "score = 0.6 * spend + 0.4 * incidents", new_x="LMARGIN", new_y="NEXT")


def _page_three(pdf: FPDF, notice_days: int) -> None:
    """A heading and one text block set in two columns."""
    pdf.set_font("Helvetica", "B", 14)
    pdf.cell(0, 9, "5. Terms in two columns", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 11)
    left = (
        "Orion Ltd supplies Sensor-Y for the Rotterdam site. Orders above USD 10,000 need approval from Procurement. "
        "Contact: Santosh Shinde. Deliveries arrive on Tuesday and Friday. Damaged goods are reported within five days. "
        "Spare sensors are held at the site."
    )
    right = (
        "ABC Ltd supplies Widget-X in the EU region. "
        f"Either party may end the agreement with {notice_days} days written notice. "
        "Personal data is handled under GDPR. Prices are fixed for one year. Invoices are paid within thirty days. "
        "Disputes go to the buyer first."
    )
    with pdf.text_columns(ncols=2, text_align="L") as cols:
        cols.write(left)
        cols.new_column()
        cols.write(right)


def build_one_pdf_review(path: Path, work: Path, notice_days: int = 90) -> Path:
    """One four-page vendor review that holds every content type the reader meets.

    Page 1: heading, paragraph, list, table with caption, footnote and a link. Page 2: picture chart with caption, a
    drawn (vector) chart and an equation line. Page 3: two columns. Page 4: a scanned page with no text layer.
    `notice_days` is the notice period written on page 3 (version 2 of the sample says 60).
    """
    chart = chart_png(work / "journey-chart.png")
    scan = scan_png(work / "journey-scan.png")
    pdf = _JourneyReport(format="A4")
    pdf.set_creation_date(FIXED)
    pdf.set_title("Vendor review")
    pdf.add_page()
    _page_one(pdf)
    pdf.add_page()
    _page_two(pdf, chart)
    pdf.add_page()
    _page_three(pdf, notice_days)
    pdf.add_page()
    pdf.image(str(scan), x=0, y=0, w=210, h=297)
    pdf.output(str(path))
    return path
