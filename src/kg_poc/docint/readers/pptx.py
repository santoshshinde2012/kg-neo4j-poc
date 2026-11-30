"""PowerPoint (PPTX) reader.

PowerPoint (PPTX): one page per slide; titles, text, tables, pictures with alt text, charts with their data, diagram
text, speaker notes (kept and labeled hidden) and hidden slides (kept and labeled hidden).
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

from kg_poc.docint.model import Block, BlockKind, Box, ReadResult
from kg_poc.docint.readers.chart_xml import chart_block
from kg_poc.docint.readers.xmlsafe import Package, PackageError, attr, find_all, first, kids, local, rel_id

_TITLES = {"title", "ctrTitle"}
_EMU_X = 9144000.0
_EMU_Y = 6858000.0


def _paragraphs(shape: ET.Element) -> list[tuple[str, bool]]:
    """Text of each paragraph and whether it is a bullet."""
    out = []
    for p in find_all(shape, "p"):
        text = "".join(t.text or "" for t in find_all(p, "t")).strip()
        if text:
            ppr = first(p, "pPr")
            bullet = first(p, "buChar") is not None or (ppr is not None and attr(ppr, "lvl") not in {"", "0"})
            out.append((text, bullet))
    return out


class _Slide:
    """Reader state for one slide."""

    def __init__(self, package: Package, part: str, number: int, size: tuple[float, float], hidden: bool) -> None:
        """Create the slide."""
        self.package = package
        self.rels = package.relationships(part)
        self.number = number
        self.size = size
        self.hidden = hidden
        self.blocks: list[Block] = []
        self.warnings: list[str] = []

    def _box(self, node: ET.Element) -> Box | None:
        """Return the bounding box of a shape, or None."""
        xfrm = first(node, "xfrm")
        off, ext = (first(xfrm, "off"), first(xfrm, "ext")) if xfrm is not None else (None, None)
        if off is None or ext is None:
            return None
        x, y, w, h = (
            float(attr(off, "x", "0")),
            float(attr(off, "y", "0")),
            float(attr(ext, "cx", "0")),
            float(attr(ext, "cy", "0")),
        )
        sx, sy = self.size
        return (round(x / sx, 4), round(y / sy, 4), round((x + w) / sx, 4), round((y + h) / sy, 4))

    def _add(
        self,
        kind: BlockKind,
        text: str,
        node: ET.Element | None = None,
        *,
        level: int = 0,
        rows: tuple[tuple[str, ...], ...] = (),
        caption: str = "",
        hidden: bool = False,
    ) -> None:
        """Add one block."""
        box = self._box(node) if node is not None else None
        self.blocks.append(
            Block(
                kind, text, self.number, box, level, rows, caption=caption, parser="pptx", hidden=self.hidden or hidden
            )
        )

    def shapes(self, tree: ET.Element) -> None:
        """Read every shape in a shape tree."""
        ordered = sorted(
            (c for c in tree if local(c.tag) in {"sp", "pic", "graphicFrame", "grpSp"}),
            key=lambda c: ((self._box(c) or (0, 0, 0, 0))[1] // 0.04, (self._box(c) or (0, 0, 0, 0))[0]),
        )
        for shape in ordered:
            kind = local(shape.tag)
            if kind == "grpSp":
                self.shapes(shape)
            elif kind == "sp":
                self.text_shape(shape)
            elif kind == "pic":
                props = first(shape, "cNvPr")
                alt = (attr(props, "descr") or attr(props, "title")) if props is not None else ""
                hid = props is not None and attr(props, "hidden") == "1"
                self._add(
                    BlockKind.FIGURE,
                    "",
                    shape,
                    caption=f"Picture: {alt}" if alt else "Picture without alt text",
                    hidden=hid,
                )
            elif kind == "graphicFrame":
                self.frame(shape)

    def text_shape(self, shape: ET.Element) -> None:
        """Read a text shape."""
        for math in (e for e in shape.iter() if local(e.tag) == "oMath"):
            self._add(BlockKind.EQUATION, "".join(x.text or "" for x in find_all(math, "t")), shape)
        ph = first(shape, "ph")
        paragraphs = _paragraphs(shape)
        if not paragraphs:
            return
        role = attr(ph, "type") if ph is not None else ""
        if role in {"sldNum", "dt", "ftr"}:
            self._add(BlockKind.FOOTER, " ".join(t for t, _ in paragraphs), shape)
        elif role in _TITLES:
            self._add(BlockKind.HEADING, " ".join(t for t, _ in paragraphs), shape, level=1)
        else:
            items = [f"- {t}" for t, bullet in paragraphs if bullet]
            if len(items) == len(paragraphs) and len(items) > 1:
                self._add(BlockKind.LIST, "\n".join(items), shape)
            else:
                for text, _ in paragraphs:
                    self._add(BlockKind.PARAGRAPH, text, shape)

    def frame(self, frame: ET.Element) -> None:
        """Read a graphic frame, such as a table or chart."""
        if (tbl := first(frame, "tbl")) is not None:
            rows = tuple(
                tuple("".join(t.text or "" for t in find_all(tc, "t")).strip() for tc in kids(tr, "tc"))
                for tr in kids(tbl, "tr")
            )
            width = max((len(r) for r in rows), default=0)
            rows = tuple(r + ("",) * (width - len(r)) for r in rows)
            self._add(BlockKind.TABLE, "\n".join(" | ".join(r) for r in rows), frame, rows=rows)
        elif (chart := first(frame, "chart")) is not None:
            self._chart(attr(chart, "id"), frame)
        elif (rel := first(frame, "relIds")) is not None:
            self._diagram(attr(rel, "dm"), frame)

    def _chart(self, rel_id: str, frame: ET.Element) -> None:
        """Read the chart that a relationship points at."""
        target = self.rels.get(rel_id, ("", ""))[1]
        try:
            block = chart_block(self.package.xml(target), self.number, "pptx-chart")
        except PackageError as exc:
            self.warnings.append(f"slide {self.number}: chart not read: {exc}")
            return
        if block is None:
            self._add(BlockKind.FIGURE, "", frame, caption="Chart without cached data")
        else:
            self.blocks.append(
                Block(
                    block.kind,
                    "",
                    page=self.number,
                    box=self._box(frame),
                    points=block.points,
                    caption=block.caption,
                    parser=block.parser,
                    hidden=self.hidden,
                )
            )

    def _diagram(self, rel_id: str, frame: ET.Element) -> None:
        """Read the text of a diagram."""
        target = self.rels.get(rel_id, ("", ""))[1]
        try:
            words = [t.text.strip() for t in find_all(self.package.xml(target), "t") if t.text and t.text.strip()]
        except PackageError:
            return
        if words:
            self._add(BlockKind.FIGURE, "", frame, caption="Diagram with the text: " + "; ".join(words))

    def notes(self) -> None:
        """Read the speaker notes."""
        for kind, target in self.rels.values():
            if kind != "notesSlide":
                continue
            try:
                shapes = find_all(self.package.xml(target), "sp")
                for sp in shapes:
                    ph = first(sp, "ph")
                    if ph is not None and attr(ph, "type") == "body":
                        text = " ".join(t for t, _ in _paragraphs(sp))
                        if text:
                            self._add(BlockKind.NOTE, f"Speaker notes: {text}", hidden=True)
            except PackageError as exc:
                self.warnings.append(f"slide {self.number}: notes not read: {exc}")


class PptxReader:
    """Reader for PPTX files."""

    name = "pptx"
    file_types = frozenset({"pptx"})

    def read(self, path: Path) -> ReadResult:
        """Read the file into typed blocks."""
        try:
            with zipfile.ZipFile(path) as z:
                return self._read(Package(z))
        except (PackageError, zipfile.BadZipFile, KeyError) as exc:
            return ReadResult((), (f"PPTX could not be read: {exc}",))

    @staticmethod
    def _read(package: Package) -> ReadResult:
        """Read the opened package into blocks."""
        main = "ppt/presentation.xml"
        root = package.xml(main)
        rels = package.relationships(main)
        size_el = first(root, "sldSz")
        size = (
            (float(attr(size_el, "cx", str(_EMU_X))), float(attr(size_el, "cy", str(_EMU_Y))))
            if size_el is not None
            else (_EMU_X, _EMU_Y)
        )
        blocks: list[Block] = []
        warnings: list[str] = []
        for number, sld in enumerate(find_all(root, "sldId"), 1):
            part = rels.get(rel_id(sld), ("", ""))[1]
            if not part:
                continue
            xml = package.xml(part)
            slide = _Slide(package, part, number, size, hidden=attr(xml, "show") == "0")
            tree = first(xml, "spTree")
            if tree is not None:
                slide.shapes(tree)
            slide.notes()
            blocks += slide.blocks
            warnings += slide.warnings
        return ReadResult(tuple(blocks), tuple(warnings))
