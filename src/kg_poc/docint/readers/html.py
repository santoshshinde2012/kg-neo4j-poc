"""HTML (and the pages inside an EPUB): headings, paragraphs, lists, tables with merged cells, figures, forms.

Scripts and styles are never read. Elements that are hidden from view (the ``hidden`` attribute or ``display:none``)
are kept and labeled hidden, because hidden text is a known way to smuggle instructions to a model; navigation,
headers and footers become metadata.
"""

from __future__ import annotations

import re
from html.parser import HTMLParser
from pathlib import Path

from kg_poc.docint.model import Block, BlockKind, ReadResult
from kg_poc.docint.readers.decoding import read_text

_SKIP = {"script", "style", "noscript", "template", "svg", "canvas"}
_NOISE = {"header": BlockKind.HEADER, "footer": BlockKind.FOOTER, "nav": BlockKind.HEADER, "aside": BlockKind.HEADER}
_TEXT_TAGS = {"p", "li", "td", "th", "caption", "figcaption", "label", "blockquote", "dt", "dd"}
_HEADINGS = {f"h{n}": n for n in range(1, 7)}
_HIDDEN_STYLE = re.compile(r"display\s*:\s*none|visibility\s*:\s*hidden", re.IGNORECASE)


class _Cell:
    """One table cell while a table is being read."""

    def __init__(self, colspan: int, rowspan: int) -> None:
        """Create the cell."""
        self.text = ""
        self.colspan = colspan
        self.rowspan = rowspan


def _span(value: str | None) -> int:
    """Parse a rowspan or colspan value."""
    return int(value) if value and value.isdigit() and int(value) > 0 else 1


def expand_table(rows: list[list[_Cell]]) -> tuple[tuple[str, ...], ...]:
    """Merged cells repeat their text across the cells they cover, so every row has every column."""
    grid: list[list[str]] = []
    pending: dict[tuple[int, int], str] = {}
    for r, row in enumerate(rows):
        out: list[str] = []
        c = 0
        for cell in row:
            while (r, c) in pending:
                out.append(pending.pop((r, c)))
                c += 1
            for dc in range(cell.colspan):
                out.append(cell.text)
                for dr in range(1, cell.rowspan):
                    pending[(r + dr, c + dc)] = cell.text
            c += cell.colspan
        while (r, c) in pending:
            out.append(pending.pop((r, c)))
            c += 1
        grid.append(out)
    width = max((len(r) for r in grid), default=0)
    return tuple(tuple(r + [""] * (width - len(r))) for r in grid)


class _Page(HTMLParser):
    """HTML parser that collects blocks for one page."""

    def __init__(self) -> None:
        """Create the page."""
        super().__init__(convert_charrefs=True)
        self.blocks: list[Block] = []
        self._skip = 0
        self._noise: list[BlockKind] = []
        self._hidden = 0
        self._hidden_tags: list[str] = []
        self._text: list[str] = []
        self._heading = 0
        self._list: list[str] = []
        self._in_li = False
        self._pre = False
        self._table: list[list[_Cell]] | None = None
        self._cell: _Cell | None = None
        self._figure_caption: list[str] | None = None
        self._pending_image: str = ""
        self._fields: list[tuple[str, str]] = []
        self._labels: dict[str, str] = {}
        self._label_for = ""
        self._math: list[str] | None = None
        self._tex: list[str] = []
        self._in_tex = False

    # -- helpers
    def _emit(self, kind: BlockKind, text: str, **kw: object) -> None:
        """Emit one block."""
        if kind in {BlockKind.CODE, BlockKind.LIST, BlockKind.TABLE}:
            text = text.strip("\n")
        else:
            text = re.sub(r"\s+", " ", text).strip()
        if text or kw.get("rows") or kw.get("caption"):
            self.blocks.append(Block(kind, text, hidden=bool(self._hidden), parser="html", **kw))  # type: ignore[arg-type]

    def _flush_text(self) -> None:
        """Emit the buffered text as a block."""
        text = "".join(self._text)
        self._text = []
        if not text.strip():
            return
        if self._noise:
            self._emit(self._noise[-1], text)
        elif self._heading:
            self._emit(BlockKind.HEADING, text, level=self._heading)
        elif self._pre:
            self._emit(BlockKind.CODE, text)
        else:
            self._emit(BlockKind.PARAGRAPH, text)

    def _math_start(self, tag: str) -> bool:
        """Return whether the tag starts a math element."""
        if tag == "math":
            self._flush_text()
            self._math, self._tex = [], []
        elif tag == "annotation" and self._math is not None:
            self._in_tex = True
        return tag in {"math", "annotation"}

    def _math_end(self, tag: str) -> bool:
        """Return whether the tag ends a math element."""
        if tag == "annotation":
            self._in_tex = False
        elif tag == "math" and self._math is not None:
            self._emit(BlockKind.EQUATION, " ".join(self._tex) if self._tex else " ".join(self._math))
            self._math = None
        return tag in {"math", "annotation"}

    # -- parser events
    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:  # noqa: PLR0912
        """Handle an opening tag."""
        a = {k: v or "" for k, v in attrs}
        if tag in _SKIP:
            self._skip += 1
            return
        if self._math_start(tag):
            return
        if "hidden" in a or _HIDDEN_STYLE.search(a.get("style", "")):
            self._hidden += 1
            self._hidden_tags.append(tag)
        if tag in _NOISE:
            self._flush_text()
            self._noise.append(_NOISE[tag])
        elif tag in _HEADINGS:
            self._flush_text()
            self._heading = _HEADINGS[tag]
        elif tag in {"ul", "ol"}:
            self._flush_text()
        elif tag == "li":
            self._flush_text()
            self._in_li = True
        elif tag == "pre":
            self._flush_text()
            self._pre = True
        elif tag in {"p", "div", "br", "section", "article", "blockquote"}:
            self._flush_text() if not self._cell else self._text.append(" ")
        elif tag == "table":
            self._flush_text()
            self._table = []
        elif tag == "tr" and self._table is not None:
            self._table.append([])
        elif tag in {"td", "th"} and self._table is not None:
            self._cell = _Cell(_span(a.get("colspan")), _span(a.get("rowspan")))
            self._table[-1].append(self._cell) if self._table else None
        elif tag == "img":
            self._pending_image = (a.get("alt") or a.get("title") or "").strip()
            if not self._figure_caption and self._pending_image:
                self._emit(BlockKind.FIGURE, "", caption=f"Image: {self._pending_image}")
        elif tag == "figure":
            self._flush_text()
            self._figure_caption = []
        elif tag in {"input", "select", "textarea"}:
            self._form_field(tag, a)
        elif tag == "label":
            self._label_for = a.get("for", "")

    _stack_hidden: list[str]

    def _form_field(self, tag: str, a: dict[str, str]) -> None:
        """Read a form field from a tag."""
        if a.get("type") in {"hidden", "submit", "button"}:
            return
        name = self._labels.get(a.get("id", ""), a.get("name") or a.get("placeholder") or tag)
        self._fields.append((name, a.get("value", "") or a.get("checked", "") or ""))

    def handle_endtag(self, tag: str) -> None:  # noqa: PLR0912
        """Handle a closing tag."""
        if tag in _SKIP:
            self._skip = max(0, self._skip - 1)
            return
        if self._math_end(tag):
            return
        if tag in _NOISE:
            self._flush_text()
            self._noise.pop() if self._noise else None
        elif tag in _HEADINGS:
            self._flush_text()
            self._heading = 0
        elif tag == "li":
            text = re.sub(r"\s+", " ", "".join(self._text)).strip()
            self._text = []
            self._in_li = False
            if text:
                self._list.append(f"- {text}")
        elif tag in {"ul", "ol"}:
            if self._list:
                self._emit(BlockKind.LIST, "\n".join(self._list))
                self._list = []
        elif tag == "pre":
            self._flush_text()
            self._pre = False
        elif tag in {"td", "th"} and self._cell is not None:
            self._cell.text = re.sub(r"\s+", " ", "".join(self._text)).strip()
            self._text = []
            self._cell = None
        elif tag == "table" and self._table is not None:
            rows = expand_table([r for r in self._table if r])
            self._table = None
            if rows:
                self._emit(BlockKind.TABLE, "\n".join(" | ".join(r) for r in rows), rows=rows)
        elif tag == "figcaption":
            pass
        elif tag == "figure":
            caption = re.sub(r"\s+", " ", "".join(self._figure_caption or [])).strip()
            self._figure_caption = None
            alt = self._pending_image
            self._emit(
                BlockKind.FIGURE, "", caption=" ".join(x for x in (caption, f"Image: {alt}" if alt else "") if x)
            )
        elif tag == "form":
            if self._fields:
                self._emit(BlockKind.FORM_FIELD, "", rows=tuple(self._fields))
                self._fields = []
        elif tag in {"p", "div", "section", "article", "blockquote"} and not self._in_li and not self._cell:
            self._flush_text()
        if self._hidden_tags and self._hidden_tags[-1] == tag:
            self._hidden_tags.pop()
            self._hidden -= 1

    def handle_data(self, data: str) -> None:
        """Handle text between tags."""
        if self._skip:
            return
        if self._math is not None:
            (self._tex if self._in_tex else self._math).append(data.strip())
            return
        if self._figure_caption is not None and not self._text:
            self._figure_caption.append(data)
            return
        if self._label_for:
            self._labels[self._label_for] = data.strip()
            self._label_for = ""
        self._text.append(data)

    def handle_comment(self, data: str) -> None:
        """Keep an HTML comment as hidden text."""
        if data.strip():
            self._emit(BlockKind.COMMENT, data)

    def close_page(self) -> list[Block]:
        """Finish the page and return its blocks."""
        self._flush_text()
        return self.blocks


def parse_html(text: str) -> list[Block]:
    """Parse HTML text into blocks."""
    page = _Page()
    page.feed(text)
    return page.close_page()


class HtmlReader:
    """Reader for HTML files."""

    name = "html"
    file_types = frozenset({"html"})

    def read(self, path: Path) -> ReadResult:
        """Read the file into typed blocks."""
        return ReadResult(tuple(parse_html(read_text(path))))
