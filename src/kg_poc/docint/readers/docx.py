"""Word (DOCX) reader.

Word (DOCX): headings by style, lists, tables with merged cells, pictures with alt text, charts with their data,
comments, footnotes, tracked changes, equations, text boxes, hidden text, headers and footers.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

from kg_poc.docint.model import Block, BlockKind, ReadResult
from kg_poc.docint.readers.chart_xml import chart_block
from kg_poc.docint.readers.xmlsafe import Package, PackageError, attr, find_all, first, kids, local

_HEADING = re.compile(r"^heading\s*(\d)$", re.IGNORECASE)


def _style_level(style: str) -> int:
    """Heading level from a style id such as Heading2, or 1 for Title; 0 for any other style."""
    if style.lower() == "title":
        return 1
    m = _HEADING.match(re.sub(r"(?<=\D)(?=\d)", " ", style))
    return int(m.group(1)) if m else 0


class _Body:
    """Reader state for the body of a DOCX file."""

    def __init__(self, package: Package, rels: dict[str, tuple[str, str]], comments: dict[str, str]) -> None:
        """Create the body."""
        self.package = package
        self.rels = rels
        self.comments = comments
        self.blocks: list[Block] = []
        self.page = 1
        self._list: list[str] = []
        self.warnings: list[str] = []

    def _flush_list(self) -> None:
        """Close the list being collected and emit it as a block."""
        if self._list:
            self.blocks.append(Block(BlockKind.LIST, "\n".join(self._list), page=self.page, parser="docx"))
            self._list = []

    def _add(self, kind: BlockKind, text: str, **kw: object) -> None:
        """Add one block."""
        self._flush_list()
        if text.strip() or kw.get("rows") or kw.get("caption") or kw.get("points"):
            self.blocks.append(Block(kind, text.strip(), page=self.page, parser="docx", **kw))  # type: ignore[arg-type]

    def walk(self, container: ET.Element) -> None:
        """Walk the children of a container in order."""
        for child in container:
            name = local(child.tag)
            if name == "p":
                self.paragraph(child)
            elif name == "tbl":
                rows = self.table(child)
                self._add(BlockKind.TABLE, "\n".join(" | ".join(r) for r in rows), rows=rows)
            elif name in {"sdt", "sdtContent", "customXml"}:
                self.walk(child)

    def runs(self, p: ET.Element) -> tuple[str, str, str]:
        """Visible text, deleted text, hidden text of one paragraph."""
        shown: list[str] = []
        deleted: list[str] = []
        hidden: list[str] = []

        def visit(el: ET.Element, state: str) -> None:
            for c in el:
                n = local(c.tag)
                if n == "del":
                    visit(c, "deleted")
                elif n == "r":
                    vanish = first(c, "vanish") is not None
                    target = deleted if state == "deleted" else hidden if vanish else shown
                    for piece in c:
                        pn = local(piece.tag)
                        if pn in {"t", "delText"}:
                            target.append(piece.text or "")
                        elif pn in {"tab", "br", "cr"}:
                            if pn == "br" and attr(piece, "type") == "page":
                                self.page += 1
                            target.append(" ")
                        elif pn == "lastRenderedPageBreak":
                            self.page += 1
                elif n in {"ins", "hyperlink", "smartTag", "sdt", "sdtContent", "fldSimple"}:
                    visit(c, state)

        visit(p, "shown")
        return "".join(shown), "".join(deleted), "".join(hidden)

    def paragraph(self, p: ET.Element) -> None:
        """Read one paragraph."""
        for math in (e for e in p.iter() if local(e.tag) == "oMath"):
            self._add(BlockKind.EQUATION, "".join(t.text or "" for t in find_all(math, "t")))
        for box in find_all(p, "txbxContent"):
            self.walk(box)
        self.drawings(p)
        for ref in find_all(p, "commentReference"):
            note = self.comments.get(attr(ref, "id"))
            if note:
                self._add(BlockKind.COMMENT, note, hidden=True)
        shown, deleted, hidden = self.runs(p)
        ppr = first(p, "pPr")
        style = attr(first(ppr, "pStyle"), "val") if ppr is not None and first(ppr, "pStyle") is not None else ""
        level = _style_level(style)
        listed = ppr is not None and first(ppr, "numPr") is not None
        if deleted.strip():
            self._add(BlockKind.TRACKED_CHANGE, f"Deleted: {deleted}", hidden=True)
        if hidden.strip():
            self._add(BlockKind.PARAGRAPH, hidden, hidden=True)
        if not shown.strip():
            return
        if level:
            self._add(BlockKind.HEADING, shown, level=level)
        elif listed or style.lower().startswith("list"):
            self._list.append(f"- {shown.strip()}")
        else:
            self._add(BlockKind.PARAGRAPH, shown)

    def drawings(self, p: ET.Element) -> None:
        """Read the pictures and charts in a paragraph."""
        for d in find_all(p, "drawing"):
            chart = first(d, "chart")
            if chart is not None:
                self.chart(attr(chart, "id"))
                continue
            props = first(d, "docPr")
            alt = (attr(props, "descr") or attr(props, "title")) if props is not None else ""
            if first(d, "blip") is not None or alt:
                self._add(BlockKind.FIGURE, "", caption=f"Picture: {alt}" if alt else "Picture without alt text")

    def chart(self, rel_id: str) -> None:
        """Read the chart that a relationship points at."""
        target = self.rels.get(rel_id, ("", ""))[1]
        try:
            block = chart_block(self.package.xml(target), self.page, "docx-chart")
        except PackageError as exc:
            self.warnings.append(f"chart not read: {exc}")
            return
        if block is None:
            self._add(BlockKind.FIGURE, "", caption="Chart without cached data")
        else:
            self._flush_list()
            self.blocks.append(block)

    def table(self, tbl: ET.Element) -> tuple[tuple[str, ...], ...]:
        """Read a table into rows of cells."""
        grid: list[list[str]] = []
        for tr in kids(tbl, "tr"):
            row: list[str] = []
            for tc in kids(tr, "tc"):
                props = first(tc, "tcPr")
                text = " ".join(
                    "".join(t.text or "" for t in find_all(p, "t")).strip() for p in find_all(tc, "p")
                ).strip()
                merge = first(props, "vMerge") if props is not None else None
                if merge is not None and attr(merge, "val") != "restart" and grid and len(row) < len(grid[-1]):
                    text = grid[-1][len(row)]
                span = first(props, "gridSpan") if props is not None else None
                row.extend([text] * (int(attr(span, "val", "1")) if span is not None else 1))
            grid.append(row)
        width = max((len(r) for r in grid), default=0)
        return tuple(tuple(r + [""] * (width - len(r))) for r in grid if any(r))


class DocxReader:
    """Reader for DOCX files."""

    name = "docx"
    file_types = frozenset({"docx"})

    def read(self, path: Path) -> ReadResult:
        """Read the file into typed blocks."""
        try:
            with zipfile.ZipFile(path) as z:
                return self._read(Package(z))
        except (PackageError, zipfile.BadZipFile, KeyError) as exc:
            return ReadResult((), (f"DOCX could not be read: {exc}",))

    def _read(self, package: Package) -> ReadResult:
        """Read the opened package into blocks."""
        main = "word/document.xml"
        comments = self._comments(package)
        body = _Body(package, package.relationships(main), comments)
        root = package.xml(main)
        container = first(root, "body")
        body.walk(container if container is not None else root)
        blocks = body.blocks
        blocks += self._notes(package, "word/footnotes.xml", "footnote")
        blocks += self._notes(package, "word/endnotes.xml", "endnote")
        blocks += self._headers_footers(package)
        return ReadResult(tuple(blocks), tuple(body.warnings))

    @staticmethod
    def _comments(package: Package) -> dict[str, str]:
        """Read the comments by id."""
        if not package.has("word/comments.xml"):
            return {}
        out: dict[str, str] = {}
        for c in find_all(package.xml("word/comments.xml"), "comment"):
            text = " ".join("".join(t.text or "" for t in find_all(p, "t")) for p in find_all(c, "p")).strip()
            author = attr(c, "author")
            out[attr(c, "id")] = f"Comment by {author}: {text}" if author else f"Comment: {text}"
        return out

    @staticmethod
    def _notes(package: Package, part: str, label: str) -> list[Block]:
        """Read the footnotes or endnotes."""
        if not package.has(part):
            return []
        out = []
        for n in find_all(package.xml(part), label):
            if attr(n, "type") in {"separator", "continuationSeparator"}:
                continue
            text = " ".join("".join(t.text or "" for t in find_all(p, "t")) for p in find_all(n, "p")).strip()
            if text:
                out.append(Block(BlockKind.PARAGRAPH, f"{label.capitalize()} {attr(n, 'id')}: {text}", parser="docx"))
        return out

    @staticmethod
    def _headers_footers(package: Package) -> list[Block]:
        """Read the headers and footers."""
        out: list[Block] = []
        seen: set[tuple[BlockKind, str]] = set()
        for name in package.names():
            m = re.fullmatch(r"word/(header|footer)\d*\.xml", name)
            if not m:
                continue
            kind = BlockKind.HEADER if m.group(1) == "header" else BlockKind.FOOTER
            text = " ".join("".join(t.text or "" for t in find_all(p, "t")) for p in find_all(package.xml(name), "p"))
            text = re.sub(r"\s+", " ", text).strip()
            if text and (kind, text) not in seen:
                seen.add((kind, text))
                out.append(Block(kind, text, parser="docx"))
        return out
