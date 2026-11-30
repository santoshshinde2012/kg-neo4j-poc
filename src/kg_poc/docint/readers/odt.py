"""OpenDocument text (ODT) reader.

OpenDocument text (ODT): headings by outline level, lists, tables, pictures with alt text, comments, notes, headers
and footers.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

from kg_poc.docint.model import Block, BlockKind, ReadResult
from kg_poc.docint.readers.xmlsafe import Package, PackageError, attr, find_all, first, kids, local


def _text(el: ET.Element) -> str:
    """Return the text of an element."""
    parts: list[str] = []

    def visit(node: ET.Element) -> None:
        if node.text and local(node.tag) not in {"annotation", "note", "title", "desc"}:
            parts.append(node.text)
        for c in node:
            n = local(c.tag)
            if n == "s":
                parts.append(" " * int(attr(c, "c", "1")))
            elif n in {"tab", "line-break"}:
                parts.append(" ")
            elif n not in {"annotation", "note"}:
                visit(c)
            if c.tail:
                parts.append(c.tail)

    visit(el)
    return "".join(parts).strip()


class _Odt:
    """Reader state for an ODT document."""

    def __init__(self) -> None:
        """Create the ODT."""
        self.blocks: list[Block] = []

    def walk(self, container: ET.Element) -> None:
        """Walk the children of a container in order."""
        for el in container:
            name = local(el.tag)
            if name == "h":
                text = _text(el)
                if text:
                    self.blocks.append(
                        Block(BlockKind.HEADING, text, level=int(attr(el, "outline-level", "1")), parser="odt")
                    )
                self.extras(el)
            elif name == "p":
                text = _text(el)
                if text:
                    self.blocks.append(Block(BlockKind.PARAGRAPH, text, parser="odt"))
                self.extras(el)
            elif name == "list":
                items = [f"- {_text(i)}" for i in find_all(el, "p") if _text(i)]
                if items:
                    self.blocks.append(Block(BlockKind.LIST, "\n".join(items), parser="odt"))
            elif name == "table":
                self.table(el)
            elif name in {"section", "text-box"}:
                self.walk(el)

    def extras(self, el: ET.Element) -> None:
        """Read notes and annotations on an element."""
        for frame in find_all(el, "frame"):
            if first(frame, "image") is not None:
                title = first(frame, "title")
                desc = first(frame, "desc")
                alt = " ".join("".join(x.itertext()).strip() for x in (title, desc) if x is not None).strip()
                self.blocks.append(
                    Block(
                        BlockKind.FIGURE,
                        "",
                        caption=f"Picture: {alt}" if alt else "Picture without alt text",
                        parser="odt",
                    )
                )
        for note in find_all(el, "annotation"):
            text = " ".join(_text(p) for p in find_all(note, "p"))
            if text:
                self.blocks.append(Block(BlockKind.COMMENT, f"Comment: {text}", parser="odt", hidden=True))
        for note in find_all(el, "note"):
            body = first(note, "note-body")
            text = _text(body) if body is not None else ""
            if text:
                self.blocks.append(Block(BlockKind.PARAGRAPH, f"Note: {text}", parser="odt"))

    def table(self, table: ET.Element) -> None:
        """Read a table."""
        rows: list[tuple[str, ...]] = []
        for tr in find_all(table, "table-row"):
            row: list[str] = []
            for cell in kids(tr, "table-cell") + kids(tr, "covered-table-cell"):
                text = " ".join(_text(p) for p in find_all(cell, "p")).strip()
                row.extend([text] * min(int(attr(cell, "number-columns-repeated", "1")), 50))
            if any(row):
                rows.append(tuple(row))
        width = max((len(r) for r in rows), default=0)
        grid = tuple(r + ("",) * (width - len(r)) for r in rows)
        if grid:
            self.blocks.append(Block(BlockKind.TABLE, "\n".join(" | ".join(r) for r in grid), rows=grid, parser="odt"))


class OdtReader:
    """Reader for ODT files."""

    name = "odt"
    file_types = frozenset({"odt"})

    def read(self, path: Path) -> ReadResult:
        """Read the file into typed blocks."""
        try:
            with zipfile.ZipFile(path) as z:
                package = Package(z)
                content = package.xml("content.xml")
                odt = _Odt()
                body = first(content, "text")
                odt.walk(body if body is not None else content)
                blocks = odt.blocks
                if package.has("styles.xml"):
                    styles = package.xml("styles.xml")
                    for tag, kind in (("header", BlockKind.HEADER), ("footer", BlockKind.FOOTER)):
                        for el in find_all(styles, tag):
                            text = " ".join(_text(p) for p in find_all(el, "p")).strip()
                            if text:
                                blocks.append(Block(kind, text, parser="odt"))
        except (PackageError, zipfile.BadZipFile, KeyError) as exc:
            return ReadResult((), (f"ODT could not be read: {exc}",))
        return ReadResult(tuple(blocks))
