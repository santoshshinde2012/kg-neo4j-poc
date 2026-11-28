from __future__ import annotations

from pathlib import Path

import pytest

from kg_poc.domain.model import Page
from kg_poc.ingest.readers.markdown import MarkdownReader
from kg_poc.ingest.readers.pdf import PdfTextReader
from kg_poc.ingest.readers.registry import ReaderRegistry, UnsupportedFormatError
from tests.helpers import V1


def test_markdown_reader_splits_on_page_markers(tmp_path: Path) -> None:
    path = tmp_path / "x.md"
    path.write_text("intro\n<!-- page 2 -->\n## A\ntext\n<!-- PAGE 4 -->\nlast\n", encoding="utf-8")
    pages = MarkdownReader().read(path)
    assert [(p.number, p.text) for p in pages] == [(1, "intro"), (2, "## A\ntext"), (4, "last")]
    assert {p.reader for p in pages} == {"markdown-text"}


def test_pdf_reader_reads_the_text_layer_page_by_page() -> None:
    pages = PdfTextReader().read(V1 / "manuals" / "compact-oven-450-manual-v1.pdf")
    assert [p.number for p in pages] == [1, 2]
    assert "| Chicken wings | Convection | 200 | °C | 25 to 30 minutes | Baking tray | F1 |" in pages[0].text
    assert pages[1].text.splitlines()[0].startswith("| Food | Mode | Temperature")
    assert "F1: Preheat the oven for 5 minutes first." in pages[1].text


def test_registry_routes_by_suffix_and_reports_unknown_formats() -> None:
    registry = ReaderRegistry([MarkdownReader(), PdfTextReader()])
    assert registry.reader_for(Path("a.PDF")).name == "pdf-text-layer"
    assert registry.reader_for(Path("a.txt")).name == "markdown-text"
    with pytest.raises(UnsupportedFormatError, match=r"\.png"):
        registry.reader_for(Path("scan.png"))
    assert ".png" not in registry.supported_suffixes


class _ExtraReader:
    """A new format plugs in by registration only (open/closed)."""

    name = "csv-cells"
    suffixes = frozenset({".csv"})

    def read(self, path: Path) -> list[Page]:
        return [Page(1, path.read_text(encoding="utf-8"), self.name)]


def test_new_reader_extends_registry_without_core_changes(tmp_path: Path) -> None:
    registry = ReaderRegistry([MarkdownReader(), _ExtraReader()])
    f = tmp_path / "t.csv"
    f.write_text("a,b", encoding="utf-8")
    assert registry.reader_for(f).read(f)[0].reader == "csv-cells"


def test_registry_rejects_two_readers_for_one_suffix() -> None:
    with pytest.raises(ValueError, match="two readers"):
        ReaderRegistry([MarkdownReader(), MarkdownReader()])
