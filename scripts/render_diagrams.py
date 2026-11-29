"""Draw the architecture, graph-model and use-case figures as SVG, plus PNG when a converter is present.

The figures have no title in the image. Labels sit next to elements. Arrows have no text on them.

    python scripts/render_diagrams.py
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Any

cairosvg: Any = None
try:
    import cairosvg as _cairosvg
except (ImportError, OSError):  # cairosvg missing, or its native cairo library is not installed
    pass
else:
    cairosvg = _cairosvg

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "images"

INK = "#0f172a"
MUTED = "#475569"
LINE = "#64748b"
BORDER = "#334155"
ACCENT = "#1d4ed8"
FILL = "#ffffff"
SOFT = "#f1f5f9"
SOFT_BORDER = "#94a3b8"
AMBER_BORDER = "#b45309"
AMBER_FILL = "#fffbeb"

ICONS: dict[str, str] = {
    "file": "M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z M14 3v5h5",
    "book": "M4 5a2 2 0 0 1 2-2h12v18H6a2 2 0 0 0-2 2V5z M8 7h8 M8 11h8",
    "inbox": "M3 12h5l2 3h4l2-3h5 M3 12v6a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-6 M3 12l3-7h12l3 7",
    "table": "M4 5h16v14H4z M4 10h16 M4 15h16 M10 5v14",
    "check": "M6 12.5l4 4 8-9 M20 12a8 8 0 1 1-16 0 8 8 0 0 1 16 0z",
    "hold": "M12 8v5 M12 16.5h.01 M12 4a8 8 0 1 0 0 16 8 8 0 0 0 0-16z",
    "graph": (
        "M6 16a2 2 0 1 0 0-4 2 2 0 0 0 0 4z M16 8a2 2 0 1 0 0-4 2 2 0 0 0 0 4z M18 "
        "18a2 2 0 1 0 0-4 2 2 0 0 0 0 4z M7.7 12.7l6.6-5.4 M17.2 15.2l-2.4-5"
    ),
    "pages": (
        "M7 5h8a2 2 0 0 1 2 2v10 M7 5a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h8a2 2 0 0 0 2-2V7a2 2 0 0 0-2-2z M9 10h6 M9 14h4"
    ),
    "shield": "M12 3l8 4v5c0 5-3.4 8.4-8 10-4.6-1.6-8-5-8-10V7z M9 12l2 2 4-4",
    "pin": "M12 13a3 3 0 1 0 0-6 3 3 0 0 0 0 6z M12 13v8",
    "box": "M4 8l8-4 8 4-8 4z M4 8v8l8 4 8-4V8 M12 12v8",
    "question": "M9 9a3 3 0 1 1 4.2 2.7c-.8.4-1.2.9-1.2 1.8V15 M12 18h.01 M12 4a8 8 0 1 0 0 16 8 8 0 0 0 0-16z",
    "route": "M6 17a2 2 0 1 0 0-4 2 2 0 0 0 0 4z M18 7a2 2 0 1 0 0-4 2 2 0 0 0 0 4z M8 15h3a3 3 0 0 0 3-3V9",
    "tags": "M4 8v4.5L12.5 21l7.5-7.5L12 5H7.5z M8 8a1 1 0 1 0 0-2 1 1 0 0 0 0 2z",
    "query": "M5 6h14 M5 10h10 M5 14h14 M5 18h8",
    "search": "M11 11a5 5 0 1 0 0-10 5 5 0 0 0 0 10z M20 20l-4.3-4.3",
    "link": "M10 13a5 5 0 0 0 7.5.5l2-2a5 5 0 0 0-7-7l-1.2 1.2 M14 11a5 5 0 0 0-7.5-.5l-2 2a5 5 0 0 0 7 7L12.3 18",
    "answer": "M5 5h14v10H8l-3 3z",
    "food": "M7 11c0-4 2-7 2-7s2 3 2 7 M15 11c0-4 2-7 2-7s2 3 2 7 M5 11h14v2a6 6 0 0 1-14 0z",
    "mode": (
        "M12 4v2 M12 18v2 M4 12h2 M18 12h2 M6.3 6.3l1.4 1.4 M16.3 16.3l1.4 1.4 M6.3 "
        "17.7l1.4-1.4 M16.3 7.7l1.4-1.4 M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6z"
    ),
    "spark": "M9 3l-1 7h4L9 21l7-9h-4z",
    "alias": "M7 8a5 5 0 1 1 0 8 M17 8a5 5 0 1 0 0 8",
    "undo": "M9 14L4 9l5-5 M4 9h10a6 6 0 0 1 0 12h-3",
}


def icon_svg(name: str, x: float, y: float, size: float = 22, color: str = INK) -> str:
    path = ICONS[name]
    scale = size / 24
    return (
        f'<g transform="translate({x:.1f} {y:.1f}) scale({scale:.3f})" fill="none" '
        f'stroke="{color}" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round">'
        f'<path d="{path}"/></g>'
    )


class Fig:
    def __init__(self, w: int, h: int) -> None:
        self.w, self.h = w, h
        self.parts: list[str] = []

    def cluster(self, x: float, y: float, w: float, h: float, label: str) -> None:
        self.parts.append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="18" fill="{SOFT}" '
            f'stroke="{SOFT_BORDER}" stroke-width="1.25"/>'
        )
        self.parts.append(
            f'<text x="{x + 22}" y="{y + 32}" font-family="Inter, Arial, sans-serif" '
            f'font-size="15" font-weight="600" fill="{MUTED}">{label}</text>'
        )

    def box(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        *,
        icon: str,
        label: str,
        accent: bool = False,
        warn: bool = False,
    ) -> tuple[float, float, float, float]:
        fill, border = FILL, BORDER
        if warn:
            fill, border = AMBER_FILL, AMBER_BORDER
        if accent:
            border = ACCENT
        sw = 2 if accent else 1.5
        self.parts.append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="{fill}" '
            f'stroke="{border}" stroke-width="{sw}"/>'
        )
        iy = y + (h - 22) / 2
        self.parts.append(icon_svg(icon, x + 14, iy, 22, ACCENT if accent else INK))
        self.parts.append(
            f'<text x="{x + 46}" y="{y + h / 2 + 5}" font-family="Inter, Arial, sans-serif" '
            f'font-size="15" font-weight="600" fill="{INK}">{label}</text>'
        )
        return x, y, w, h

    def arrow(self, x1: float, y1: float, x2: float, y2: float, *, dashed: bool = False) -> None:
        dash = ' stroke-dasharray="6 5"' if dashed else ""
        self.parts.append(
            f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
            f'stroke="{LINE}" stroke-width="1.75" marker-end="url(#arrow)"{dash}/>'
        )

    def polyline(self, points: list[tuple[float, float]], *, dashed: bool = False, arrow: bool = True) -> None:
        pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in points)
        dash = ' stroke-dasharray="6 5"' if dashed else ""
        end = ' marker-end="url(#arrow)"' if arrow else ""
        self.parts.append(f'<polyline points="{pts}" fill="none" stroke="{LINE}" stroke-width="1.75"{end}{dash}/>')

    def midlabel(self, x: float, y: float, text: str) -> None:
        self.parts.append(
            f'<text x="{x:.1f}" y="{y:.1f}" font-family="Inter, Arial, sans-serif" '
            f'font-size="12" font-weight="600" fill="{MUTED}" text-anchor="middle">{text}</text>'
        )

    def svg(self) -> str:
        return "\n".join(
            [
                f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" '
                f'viewBox="0 0 {self.w} {self.h}">',
                "<defs>",
                f'<marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" '
                f'markerHeight="8" orient="auto-start-reverse">'
                f'<path d="M 0 0 L 10 5 L 0 10 z" fill="{LINE}"/></marker>',
                "</defs>",
                f'<rect width="{self.w}" height="{self.h}" fill="{FILL}"/>',
                *self.parts,
                "</svg>",
                "",
            ]
        )

    def write(self, name: str) -> None:
        OUT.mkdir(parents=True, exist_ok=True)
        dest = OUT / name
        dest.write_text(self.svg(), encoding="utf-8")
        png = dest.with_suffix(".png")
        if tool := shutil.which("rsvg-convert"):
            subprocess.run(  # noqa: S603
                [tool, "-w", str(self.w), "-h", str(self.h), "-o", str(png), str(dest)],
                check=True,
            )
            return
        if cairosvg is None:
            return
        cairosvg.svg2png(url=str(dest), write_to=str(png), output_width=self.w, output_height=self.h)


def right(box: tuple[float, float, float, float]) -> tuple[float, float]:
    x, y, w, h = box
    return x + w, y + h / 2


def left(box: tuple[float, float, float, float]) -> tuple[float, float]:
    x, y, _w, h = box
    return x, y + h / 2


def bottom(box: tuple[float, float, float, float]) -> tuple[float, float]:
    x, y, w, h = box
    return x + w / 2, y + h


def top(box: tuple[float, float, float, float]) -> tuple[float, float]:
    x, y, w, _h = box
    return x + w / 2, y


def architecture() -> None:
    fig = Fig(1600, 900)
    bw, bh = 188, 64

    fig.cluster(40, 28, 1520, 430, "Build a release")
    manuals = fig.box(72, 92, bw, bh, icon="file", label="Manuals")
    catalog = fig.box(72, 176, bw, bh, icon="book", label="Catalog")
    readers = fig.box(348, 134, bw, bh, icon="inbox", label="Readers")
    extract = fig.box(624, 134, bw, bh, icon="table", label="Extract")
    validate = fig.box(900, 134, bw, bh, icon="check", label="Validate")
    held = fig.box(1176, 254, bw, bh, icon="hold", label="Held", warn=True)
    passages = fig.box(624, 254, bw, bh, icon="pages", label="Passages")
    graph = fig.box(900, 254, bw, bh, icon="graph", label="Graph")
    gates = fig.box(762, 372, bw, bh, icon="shield", label="Six gates", accent=True)
    active = fig.box(1038, 372, bw, bh, icon="pin", label="Active pointer", accent=True)

    fig.arrow(*right(manuals), readers[0], 134 + bh / 2)
    fig.arrow(*right(catalog), readers[0], 134 + bh / 2)
    fig.arrow(*right(readers), *left(extract))
    fig.arrow(*right(extract), *left(validate))
    fig.arrow(*bottom(extract), *top(passages))
    fig.arrow(*bottom(validate), *top(graph))
    fig.arrow(*right(validate), held[0], held[1] + 8)
    fig.arrow(*bottom(passages), gates[0] + 40, gates[1])
    fig.arrow(*bottom(graph), gates[0] + bw - 40, gates[1])
    fig.arrow(*right(gates), *left(active))

    fig.cluster(40, 480, 1520, 390, "Answer a question")
    aw, ah = 176, 64
    y_mid = 650
    question = fig.box(64, y_mid, aw, ah, icon="question", label="Question")
    router = fig.box(315, y_mid, aw, ah, icon="route", label="Router")
    resolve = fig.box(566, y_mid, aw, ah, icon="tags", label="Resolve")
    cypher = fig.box(817, 590, aw, ah, icon="query", label="Cypher")
    search = fig.box(817, 710, aw, ah, icon="search", label="Search")
    check = fig.box(1068, y_mid, aw, ah, icon="link", label="Support check")
    answer = fig.box(1319, y_mid, aw, ah, icon="answer", label="Answer", accent=True)

    fig.arrow(*right(question), *left(router))
    fig.arrow(*right(router), *left(resolve))
    fig.arrow(*right(resolve), *left(cypher))
    fig.arrow(*right(resolve), *left(search))
    fig.arrow(*right(cypher), *left(check))
    fig.arrow(*right(search), *left(check))
    fig.arrow(*right(check), *left(answer))
    # Active pointer scopes retrieval and the support check (no text on the line).
    fig.arrow(*bottom(active), check[0] + aw / 2, check[1], dashed=True)

    fig.write("architecture.svg")


def graph_model() -> None:
    fig = Fig(1400, 820)
    bw, bh = 220, 72
    feature = fig.box(100, 390, bw, bh, icon="spark", label="Feature")
    appliance = fig.box(400, 390, bw, bh, icon="box", label="Appliance")
    use = fig.box(700, 382, 220, 88, icon="box", label="Use instruction", accent=True)
    manual = fig.box(1060, 390, bw, bh, icon="file", label="Manual")
    food = fig.box(700, 88, bw, bh, icon="food", label="Food")
    mode = fig.box(700, 684, bw, bh, icon="mode", label="Mode")
    alias = fig.box(100, 684, bw, bh, icon="alias", label="Alias")

    fig.arrow(*left(use), *right(appliance))
    fig.midlabel(660, 374, "FOR_APPLIANCE")

    fig.arrow(*top(use), *bottom(food))
    fig.midlabel(850, 300, "FOR_FOOD")

    fig.arrow(*bottom(use), *top(mode))
    fig.midlabel(850, 620, "IN_MODE")

    fig.arrow(*right(use), *left(manual))
    fig.midlabel(990, 374, "STATED_IN")

    fig.arrow(*left(appliance), *right(feature))
    fig.midlabel(360, 374, "HAS_FEATURE")

    # HAS_MANUAL leaves Appliance downward, goes left, then along the top, so it
    # does not cross the NAMES path to Food or FOR_FOOD.
    fig.polyline(
        [
            bottom(appliance),
            (appliance[0] + bw / 2, 548),
            (16, 548),
            (16, 40),
            (manual[0] + bw / 2, 40),
            top(manual),
        ]
    )
    fig.midlabel(manual[0] + bw + 56, 230, "HAS_MANUAL")

    fig.arrow(*right(alias), *left(mode))
    fig.midlabel(510, 672, "NAMES")

    # NAMES to Food uses a left rail so it never crosses Appliance or Use instruction.
    fig.polyline(
        [
            left(alias),
            (48, alias[1] + bh / 2),
            (48, food[1] + bh / 2),
            left(food),
        ]
    )
    fig.midlabel(48 + 64, food[1] + bh / 2 - 12, "NAMES")
    fig.write("graph-model.svg")


def use_case() -> None:
    """The use case on one page: ask a question (top), keep the answers current as manuals change (bottom)."""
    fig = Fig(1600, 770)
    bw, bh = 190, 64
    xs = [72 + i * 316 for i in range(5)]

    fig.cluster(40, 28, 1520, 350, "Ask a question")
    y = 130
    question = fig.box(xs[0], y, bw, bh, icon="question", label="Question")
    graph = fig.box(xs[1], y, bw, bh, icon="graph", label="Graph facts")
    passages = fig.box(xs[2], y, bw, bh, icon="pages", label="Manual text")
    check = fig.box(xs[3], y, bw, bh, icon="link", label="Evidence check")
    answer = fig.box(xs[4], y, bw, bh, icon="answer", label="Cited answer", accent=True)
    fig.arrow(*right(question), *left(graph))
    fig.arrow(*right(graph), *left(passages))
    fig.arrow(*right(passages), *left(check))
    fig.arrow(*right(check), *left(answer))

    y2 = 270
    context = fig.box(xs[1] - 220, y2, bw, bh, icon="hold", label="Needs context", warn=True)
    ambiguous = fig.box(xs[1], y2, bw, bh, icon="tags", label="Ambiguous name", warn=True)
    missing = fig.box(xs[2], y2, bw, bh, icon="search", label="Not found", warn=True)
    gx, gy = bottom(graph)
    fig.polyline([(gx, gy), (gx, 232), (top(context)[0], 232), top(context)], dashed=True)
    fig.arrow(gx, gy, *top(ambiguous), dashed=True)
    fig.arrow(*bottom(passages), *top(missing), dashed=True)

    fig.cluster(40, 410, 1520, 330, "Keep answers current")
    y3 = 520
    manual = fig.box(xs[0], y3, bw, bh, icon="file", label="New manual")
    candidate = fig.box(xs[1], y3, bw, bh, icon="box", label="Candidate")
    gates = fig.box(xs[2], y3, bw, bh, icon="shield", label="Six gates", accent=True)
    live = fig.box(xs[3], y3, bw, bh, icon="pin", label="Live release", accent=True)
    back = fig.box(xs[4], y3, bw, bh, icon="undo", label="Roll back")
    failed = fig.box(xs[2], 640, bw, bh, icon="hold", label="Kept out", warn=True)
    fig.arrow(*right(manual), *left(candidate))
    fig.arrow(*right(candidate), *left(gates))
    fig.arrow(*right(gates), *left(live))
    fig.arrow(*right(live), *left(back))
    fig.arrow(*bottom(gates), *top(failed), dashed=True)
    # The live release is the one every question reads from.
    fig.arrow(*top(live), *bottom(check), dashed=True)
    fig.write("use-case.svg")


def main() -> None:
    architecture()
    graph_model()
    use_case()
    written = sorted(p.name for p in OUT.iterdir() if p.suffix in {".svg", ".png"})
    print("wrote", *written)


if __name__ == "__main__":
    main()
