"""Excel (XLSX) reader.

Excel (XLSX): one table per sheet with merged cells filled in, formulas kept with last values, hidden sheets and
rows labeled hidden, cell comments, charts with their data and pictures with alt text.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

from kg_poc.docint.model import Block, BlockKind, ReadResult
from kg_poc.docint.readers.chart_xml import chart_block
from kg_poc.docint.readers.xmlsafe import Package, PackageError, attr, find_all, first, kids, text_of

_MAX_ROWS = 20_000
_REF = re.compile(r"([A-Z]+)(\d+)")


def _column(letters: str) -> int:
    """Convert a column name such as AB to its number."""
    n = 0
    for ch in letters:
        n = n * 26 + ord(ch) - 64
    return n - 1


def _cell_pos(ref: str) -> tuple[int, int]:
    """Convert a cell reference such as B3 to a row and column."""
    m = _REF.fullmatch(ref)
    return (int(m.group(2)) - 1, _column(m.group(1))) if m else (0, 0)


def _shared(package: Package) -> list[str]:
    """Read the shared strings."""
    if not package.has("xl/sharedStrings.xml"):
        return []
    return [text_of(si, "t") for si in kids(package.xml("xl/sharedStrings.xml"), "si")]


def _value(c: ET.Element, strings: list[str]) -> tuple[str, bool]:
    """The cell's text and whether it holds a formula."""
    kind = attr(c, "t")
    raw = text_of(c, "v")
    formula = first(c, "f") is not None
    if kind == "s" and raw.isdigit() and int(raw) < len(strings):
        return strings[int(raw)], formula
    if kind == "inlineStr":
        return text_of(c, "t"), formula
    if kind == "b":
        return ("TRUE" if raw == "1" else "FALSE"), formula
    if kind == "n" or not kind:
        try:
            number = float(raw)
            return (str(int(number)) if number == int(number) else f"{number:g}"), formula
        except ValueError:
            return raw, formula
    return raw, formula


class _Sheet:
    """Reader state for one worksheet."""

    def __init__(self, package: Package, name: str, part: str, hidden: bool, strings: list[str]) -> None:
        """Create the sheet."""
        self.package, self.name, self.part, self.hidden, self.strings = package, name, part, hidden, strings
        self.blocks: list[Block] = [Block(BlockKind.HEADING, f"Sheet: {name}", level=1, parser="xlsx", hidden=hidden)]
        self.warnings: list[str] = []

    def read(self) -> None:
        """Read the sheet into blocks."""
        xml = self.package.xml(self.part)
        cells: dict[tuple[int, int], str] = {}
        hidden_rows: set[int] = set()
        formulas = 0
        for row in find_all(xml, "row"):
            r = int(attr(row, "r", "0")) - 1
            if attr(row, "hidden") == "1":
                hidden_rows.add(r)
            for c in kids(row, "c"):
                text, is_formula = _value(c, self.strings)
                formulas += is_formula
                if text != "":
                    cells[_cell_pos(attr(c, "r"))] = text
        for merge in find_all(xml, "mergeCell"):
            first_ref, _, last_ref = attr(merge, "ref").partition(":")
            if not last_ref:
                continue
            (r1, c1), (r2, c2) = _cell_pos(first_ref), _cell_pos(last_ref)
            for row_no in range(r1, r2 + 1):
                for col_no in range(c1, c2 + 1):
                    if (r1, c1) in cells:
                        cells[(row_no, col_no)] = cells[(r1, c1)]
        self._tables(cells, hidden_rows, formulas)
        self._comments()
        self._drawings()

    def _tables(self, cells: dict[tuple[int, int], str], hidden_rows: set[int], formulas: int) -> None:
        """Find the tables in the cells."""
        if not cells:
            self.warnings.append(f"sheet '{self.name}' has no values")
            return
        rows_idx = sorted({r for r, _ in cells})
        if len(rows_idx) > _MAX_ROWS:
            self.warnings.append(
                f"sheet '{self.name}' has {len(rows_idx):,} rows; only the first {_MAX_ROWS:,} are read"
            )
            rows_idx = rows_idx[:_MAX_ROWS]
        width = max(c for _, c in cells) + 1
        header = tuple(cells.get((rows_idx[0], c), "") for c in range(width))
        visible = [tuple(cells.get((r, c), "") for c in range(width)) for r in rows_idx[1:] if r not in hidden_rows]
        hidden = [tuple(cells.get((r, c), "") for c in range(width)) for r in rows_idx[1:] if r in hidden_rows]
        note = f"{formulas} formula cell(s) kept with their last calculated values" if formulas else ""
        self._table((header, *visible), self.hidden, note)
        if hidden:
            self._table((header, *hidden), True, "")

    def _table(self, rows: tuple[tuple[str, ...], ...], hidden: bool, caption: str) -> None:
        """Build one table block."""
        self.blocks.append(
            Block(
                BlockKind.TABLE,
                "\n".join(" | ".join(r) for r in rows),
                rows=rows,
                caption=caption,
                parser="xlsx",
                hidden=hidden,
            )
        )

    def _comments(self) -> None:
        """Read the cell comments."""
        for kind, target in self.package.relationships(self.part).values():
            if kind == "comments" and self.package.has(target):
                for c in find_all(self.package.xml(target), "comment"):
                    text = text_of(c, "t").strip()
                    if text:
                        self.blocks.append(
                            Block(BlockKind.COMMENT, f"Comment on {attr(c, 'ref')}: {text}", parser="xlsx", hidden=True)
                        )

    def _drawings(self) -> None:
        """Read the charts and pictures."""
        for kind, drawing in self.package.relationships(self.part).values():
            if kind != "drawing" or not self.package.has(drawing):
                continue
            rels = self.package.relationships(drawing)
            xml = self.package.xml(drawing)
            for ch in find_all(xml, "chart"):
                target = rels.get(attr(ch, "id"), ("", ""))[1]
                block = chart_block(self.package.xml(target), 1, "xlsx-chart") if self.package.has(target) else None
                if block is not None:
                    self.blocks.append(block)
            for pic in find_all(xml, "pic"):
                props = first(pic, "cNvPr")
                alt = attr(props, "descr") if props is not None else ""
                self.blocks.append(
                    Block(
                        BlockKind.FIGURE,
                        "",
                        caption=f"Picture: {alt}" if alt else "Picture without alt text",
                        parser="xlsx",
                    )
                )


class XlsxReader:
    """Reader for XLSX files."""

    name = "xlsx"
    file_types = frozenset({"xlsx"})

    def read(self, path: Path) -> ReadResult:
        """Read the file into typed blocks."""
        try:
            with zipfile.ZipFile(path) as z:
                return self._read(Package(z))
        except (PackageError, zipfile.BadZipFile, KeyError) as exc:
            return ReadResult((), (f"XLSX could not be read: {exc}",))

    @staticmethod
    def _read(package: Package) -> ReadResult:
        """Read the opened package into blocks."""
        main = "xl/workbook.xml"
        rels = package.relationships(main)
        strings = _shared(package)
        blocks: list[Block] = []
        warnings: list[str] = []
        for sheet in find_all(package.xml(main), "sheet"):
            part = rels.get(attr(sheet, "id"), ("", ""))[1]
            if not part or not package.has(part):
                warnings.append(f"sheet '{attr(sheet, 'name')}' has no data part")
                continue
            reader = _Sheet(
                package, attr(sheet, "name"), part, attr(sheet, "state") in {"hidden", "veryHidden"}, strings
            )
            reader.read()
            blocks += reader.blocks
            warnings += reader.warnings
        return ReadResult(tuple(blocks), tuple(warnings))
