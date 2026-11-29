"""Draw the sample manual as a document page, from the real manual file and the real saved runs.

Two images are written to docs/images/walkthrough/, each as SVG (text outlined, so no font is needed) plus a 2x PNG:

- `doc-manual.svg`: the manual as a reader would see it, with nothing added;
- `doc-manual-evidence.svg`: the same pages with line numbers, and the lines the answered question rests on
  highlighted, each with a short note. The lines and ids come from scripts/walkthrough_trace.py, which reads the
  saved outputs of the real run. Nothing is typed in by hand.

    uv run --with pillow python scripts/render_walkthrough_document.py
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from visuals import fonts, output
from visuals.canvas import Canvas
from visuals.theme import LIGHT
from walkthrough_trace import Trace, load

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "images" / "walkthrough"

PAGE_W = 600
PAD = 40
GUTTER = 44
NOTES_W = 300
GAP = 28
DESK_MARGIN = 20
BODY = 13
SMALL = 12
INK = "#1F2328"
MUTED = "#59636E"
LINE = "#D0D7DE"
PAPER = "#FFFFFF"
DESK = "#F6F8FA"
EVIDENCE = ("#FFF8C5", "#D4A72C")  # fill, stroke
CONTEXT = ("#DDF4FF", "#54AEFF")
HELD = ("#FFEBE9", "#FF8182")
OTHER = ("#EAEEF2", "#8C959F")
BADGE = {"evidence": "#9A6700", "context": "#0969DA", "held": "#CF222E", "other": "#59636E"}


@dataclass(slots=True)
class Layout:
    """Where each source line ended up, in canvas pixels, plus what to paint."""

    height: float = 0
    line_y: dict[int, tuple[float, float]] = field(default_factory=dict)  # line -> top, bottom
    papers: list[tuple[float, float, int]] = field(default_factory=list)  # top, bottom, page
    texts: list[tuple[str, float, float, float, str, int, str]] = field(default_factory=list)
    rules: list[tuple[float, float, float, float]] = field(default_factory=list)
    fills: list[tuple[float, float, float, float, str]] = field(default_factory=list)


def _wrap(text: str, size: float, weight: int, room: float) -> list[str]:
    face = fonts.face(fonts.SANS, weight)
    out: list[str] = []
    current = ""
    for word in text.split(" "):
        trial = f"{current} {word}".strip()
        if current and face.width(trial, size) > room:
            out.append(current)
            current = word
        else:
            current = trial
    out.append(current)
    return out


def _cells(text: str) -> list[str]:
    return [c.strip() for c in text.strip().strip("|").split("|")]


def _is_separator(text: str) -> bool:
    return text.startswith("|") and set(text.replace("|", "").strip()) <= {"-", ":", " "}


def layout(lines: tuple[str, ...], x0: float) -> Layout:  # noqa: PLR0915  (one pass over the Markdown, line by line)
    """Lay the Markdown manual out as pages, top to bottom. x0 is the left edge of the paper."""
    lay = Layout()
    y = 24.0
    inner = PAGE_W - 2 * PAD
    i = 0
    paper_top = 0.0
    page = 0
    marker = re.compile(r"^<!-- page (\d+) -->$")

    def close_paper() -> None:
        nonlocal y
        if page:
            y += PAD
            lay.papers.append((paper_top, y, page))
            y += GAP

    while i < len(lines):
        number, text = i + 1, lines[i]
        m = marker.match(text)
        if m:
            close_paper()
            page = int(m.group(1))
            paper_top = y
            lay.line_y[number] = (y, y)
            y += PAD
            i += 1
            continue
        top = y
        if text.startswith("# "):
            for part in _wrap(text[2:], 22, 700, inner):
                lay.texts.append((part, x0 + PAD, y + 22, 22, INK, 700, fonts.SANS))
                y += 32
            y += 6
        elif text.startswith("## "):
            y += 8
            top = y
            lay.texts.append((text[3:], x0 + PAD, y + 16, 16, INK, 700, fonts.SANS))
            y += 28
        elif not text.strip():
            y += 8
            lay.line_y[number] = (top, y)
            i += 1
            continue
        elif text.startswith("|"):
            block = []
            while i < len(lines) and lines[i].startswith("|"):
                block.append((i + 1, lines[i]))
                i += 1
            y = _table(lay, block, x0 + PAD, y, inner)
            continue
        else:
            small = bool(re.match(r"^F\d+:", text))
            size = SMALL if small else BODY
            for part in _wrap(text, size, 500, inner):
                lay.texts.append((part, x0 + PAD, y + 14, size, MUTED if small else INK, 500, fonts.SANS))
                y += 20
        lay.line_y[number] = (top, y)
        i += 1
    close_paper()
    lay.height = y - GAP + 24
    return lay


def _table(lay: Layout, block: list[tuple[int, str]], x: float, y: float, width: float) -> float:
    rows = [(n, _cells(t)) for n, t in block if not _is_separator(t)]
    size = 12
    heads = rows[0][1]
    natural = [
        max(fonts.face(fonts.SANS, 600 if r == 0 else 500).width(row[1][c], size) for r, row in enumerate(rows)) + 18
        for c in range(len(heads))
    ]
    scale = width / sum(natural)
    widths = [w * scale for w in natural]
    row_h = 30
    top = y
    for r, (number, cells) in enumerate(rows):
        ry = y + r * row_h
        lay.line_y[number] = (ry, ry + row_h)
        if r == 0:
            lay.fills.append((x, ry, width, row_h, DESK))
        cx = x
        for c, cell in enumerate(cells):
            lay.texts.append((cell, cx + 9, ry + 19.5, size, INK, 700 if r == 0 else 500, fonts.SANS))
            cx += widths[c]
    for r in range(len(rows) + 1):
        lay.rules.append((x, y + r * row_h, x + width, y + r * row_h))
    cx = x
    for w in [0, *widths]:
        cx += w
        lay.rules.append((cx, top, cx, top + len(rows) * row_h))
    for number, text in block:
        if _is_separator(text):
            lay.line_y[number] = (y + len(rows) * row_h, y + len(rows) * row_h)
    return y + len(rows) * row_h + 14


def _notes(t: Trace) -> list[tuple[int, str, str, str]]:
    """(line, kind, badge, text) for each highlighted line, built from the traced answer."""
    row, footnote = t.evidence_lines[0], t.evidence_lines[1]
    fact = next(f for f in t.facts if f.instruction == t.answered_instruction)
    other = next(f for f in t.facts if f.instruction != t.answered_instruction)
    heading, header = t.context_lines
    marks = [
        (
            row,
            "evidence",
            "",
            f"The row the answer rests on. Passage {t.cited_passage}, use instruction {fact.instruction}, "
            f"{fact.temperature}, {fact.accessory}.",
        ),
        (
            footnote,
            "evidence",
            "",
            "Footnote F1 belongs to the row. It is kept on the instruction and printed with the answer.",
        ),
        (
            header,
            "context",
            "",
            f"The column names, under the heading on line {heading}, give the numbers their meaning.",
        ),
        (
            other_line(t, other.row),
            "other",
            "",
            f"A second fact, {other.instruction} ({other.accessory}). The question asked for {t.accessory}, "
            "so it is not used.",
        ),
        (
            t.held.line,
            "held",
            "",
            f"Held for review: {t.held.reason}. It never reached the graph.",
        ),
    ]
    ordered = sorted(marks, key=lambda m: m[0])
    return [(line, kind, "ABCDE"[i], text) for i, (line, kind, _, text) in enumerate(ordered)]


def other_line(t: Trace, row: int) -> int:
    return t.passage(next(f.passage for f in t.facts if f.row == row)).lines[0]


def draw(t: Trace, annotated: bool) -> Canvas:
    gutter = GUTTER if annotated else DESK_MARGIN
    x0 = gutter
    lay = layout(t.manual_lines, x0)
    marks = _notes(t)
    places, bottom = _place(lay, marks)
    width = gutter + PAGE_W + (NOTES_W + 48 if annotated else DESK_MARGIN)
    height = max(lay.height, bottom + 24) if annotated else lay.height
    label = (
        "The sample manual drawn as two document pages: a title block, a cleaning section, a cooking guide table "
        "with a footnote, and a note about a recipe still being tested."
    )
    if annotated:
        label = (
            "The sample manual with line numbers. Line 17 of the cooking guide table and its footnote on line 21 "
            "are highlighted as the evidence for the answer. Lines 12 and 15 give them meaning. Line 18 is a second "
            "fact that is not used, and line 19 is held for review."
        )
    c = Canvas(width, height, LIGHT, margin=1, label=label)
    c.add(f'<rect x="0" y="0" width="{width}" height="{height:g}" rx="12" fill="{DESK}" stroke="{LINE}"/>')
    for top, bottom, page in lay.papers:
        c.add(
            f'<rect x="{x0 + 0.5:g}" y="{top + 0.5:g}" width="{PAGE_W - 1}" height="{bottom - top - 1:g}" rx="6" '
            f'fill="{PAPER}" stroke="{LINE}"/>'
        )
        c.text(f"{page}", x0 + PAGE_W / 2, bottom - 14, 11, MUTED, 500, anchor="middle")

    if annotated:
        for number, kind, _, _ in marks:
            top, bottom = lay.line_y[number]
            fill, stroke = {"evidence": EVIDENCE, "context": CONTEXT, "held": HELD, "other": OTHER}[kind]
            pad = 2 if kind != "evidence" else 0
            c.add(
                f'<rect x="{x0 + PAD - 8:g}" y="{top + pad:g}" width="{PAGE_W - 2 * PAD + 16}" '
                f'height="{bottom - top - 2 * pad:g}" rx="4" fill="{fill}" stroke="{stroke}"/>'
                if kind != "evidence" or number == t.evidence_lines[0]
                else f'<rect x="{x0 + PAD - 8:g}" y="{top:g}" width="{PAGE_W - 2 * PAD + 16}" '
                f'height="{bottom - top:g}" rx="4" fill="{fill}" stroke="{stroke}"/>'
            )
    for fx, fy, fw, fh, fill in lay.fills:
        c.add(f'<rect x="{fx:g}" y="{fy:g}" width="{fw:g}" height="{fh:g}" fill="{fill}"/>')
    for x1, y1, x2, y2 in lay.rules:
        c.add(f'<path d="M{x1:g} {y1:g}L{x2:g} {y2:g}" stroke="{LINE}" stroke-width="1"/>')
    for text, tx, ty, size, color, weight, family in lay.texts:
        c.text(text, tx, ty, size, color, weight, family)

    if annotated:
        mono = fonts.MONO
        for number in range(1, len(t.manual_lines) + 1):
            top, bottom = lay.line_y[number]
            if bottom == top and number not in (1, 11):
                continue
            strong = number in {n for n, *_ in _notes(t)}
            base = top + 14 if bottom - top > 20 else (top + bottom) / 2 + 4
            if number in {n for n, k, *_ in _notes(t) if k == "evidence"}:
                base = top + (bottom - top) / 2 + 4
            c.text(str(number), gutter - 10, base, 11, INK if strong else MUTED, 600 if strong else 400, mono, "end")
        _draw_notes(c, lay, marks, places, x0 + PAGE_W + 24)
    return c


def _place(lay: Layout, marks: list[tuple[int, str, str, str]]) -> tuple[list[float], float]:
    """The top of each note, in the order of `marks`, so that notes never overlap, and the bottom of the last."""
    cursor = 0.0
    tops: list[float] = []
    for number, _, _, text in marks:
        top, bottom = lay.line_y[number]
        y = max((top + bottom) / 2 - 12, cursor)
        tops.append(y)
        cursor = y + max(12 + 17 * len(_wrap(text, SMALL, 500, NOTES_W - 32)), 28) + 12
    return tops, cursor


def _draw_notes(c: Canvas, lay: Layout, marks: list[tuple[int, str, str, str]], tops: list[float], x: float) -> None:
    for k, ((number, kind, badge, text), y) in enumerate(zip(marks, tops, strict=True)):
        top, bottom = lay.line_y[number]
        mid = (top + bottom) / 2
        color = BADGE[kind]
        edge = x - PAD - 16  # right edge of the highlight band
        elbow = x - 12 - 8 * k  # later notes bend further left, so the leaders never cross
        c.add(
            f'<path d="M{edge:g} {mid:g}H{elbow:g}V{y + 12:g}H{x + 4:g}" fill="none" stroke="{color}" '
            f'stroke-width="1.5" stroke-linejoin="round"/>'
        )
        c.add(f'<circle cx="{x + 16:g}" cy="{y + 12:g}" r="11" fill="{color}"/>')
        c.text(badge, x + 16, y + 16.5, 12, "#FFFFFF", 700, anchor="middle")
        for i, part in enumerate(_wrap(text, SMALL, 500, NOTES_W - 32)):
            c.text(part, x + 36, y + 16 + 17 * i, SMALL, INK, 500)


def main() -> None:
    t = load()
    written: list[Path] = []
    written += output.write_single("doc-manual", draw(t, False), OUT)
    written += output.write_single("doc-manual-evidence", draw(t, True), OUT)
    for path in written:
        if path.suffix == ".png":
            _optimize(path)
    print("wrote", " ".join(p.name for p in written))


def _optimize(path: Path) -> None:
    from PIL import Image  # noqa: PLC0415

    with Image.open(path) as img:
        img.convert("RGB").quantize(colors=64, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).save(
            path, optimize=True
        )


if __name__ == "__main__":
    main()
