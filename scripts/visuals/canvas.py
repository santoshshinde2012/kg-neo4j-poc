"""A tiny SVG canvas: cards with an icon tile, clusters, and connectors with arrowheads.

No titles and no text on connectors. Labels sit inside cards or beside clusters. Everything snaps to a grid so
the PNG (rendered at 2x) has crisp 1 px borders.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from xml.sax.saxutils import escape

from . import concepts, fonts, icons, theme
from .theme import Theme

ARROW_LEN = 8
ARROW_HALF = 4.5
CORNER = 8


def snap(value: float) -> float:
    """Center a 1.5 px line so it covers whole pixels at 2x."""
    return math.floor(value) + 0.25


@dataclass(frozen=True, slots=True)
class Box:
    x: float
    y: float
    w: float
    h: float

    @property
    def cx(self) -> float:
        return self.x + self.w / 2

    @property
    def cy(self) -> float:
        return self.y + self.h / 2

    @property
    def right(self) -> float:
        return self.x + self.w

    @property
    def bottom(self) -> float:
        return self.y + self.h


class Canvas:
    def __init__(self, width: float, height: float, palette: Theme, margin: float = 2, label: str = "") -> None:
        self.w = width
        self.h = height
        self.t = palette
        self.margin = margin
        self.label = label
        self._back: list[str] = []
        self._front: list[str] = []

    # ------------------------------------------------------------------ primitives

    def add(self, markup: str, front: bool = False) -> None:
        (self._front if front else self._back).append(markup)

    def text(
        self,
        value: str,
        x: float,
        baseline: float,
        size: float,
        color: str,
        weight: int = 600,
        family: str = fonts.SANS,
        anchor: str = "start",
    ) -> None:
        f = fonts.face(family, weight)
        width = f.width(value, size)
        left = {"start": x, "middle": x - width / 2, "end": x - width}[anchor]
        self.add(f'<path d="{f.path(value, left, baseline, size)}" fill="{color}"/>', front=True)

    def icon(self, concept: str, x: float, y: float, size: float, color: str, stroke: float = 2.0) -> None:
        self.add(icons.glyph(concepts.icon_name(concept), x, y, size, color, stroke), front=True)

    # ------------------------------------------------------------------ shapes

    def cluster(self, box: Box, label: str, icon: str | None = None, dashed: bool = False) -> None:
        dash = ' stroke-dasharray="6 5"' if dashed else ""
        self.add(
            f'<rect x="{box.x + 0.5:g}" y="{box.y + 0.5:g}" width="{box.w - 1:g}" height="{box.h - 1:g}" '
            f'rx="{theme.CLUSTER_R}" fill="{self.t.cluster}" stroke="{self.t.cluster_stroke}" stroke-width="1"{dash}/>'
        )
        x = box.x + 20
        if icon:
            self.icon(icon, x, box.y + 14, 16, self.t.muted, 2)
            x += 24
        if label:
            self.text(label, x, box.y + 27, 12, self.t.muted, 600)

    def pill(self, x: float, y: float, label: str, icon: str, tone: str = "accent") -> float:
        """A small rounded chip with an icon and a label; returns its width."""
        tn = self.t.tones[tone]
        size, h = 12, 28
        width = fonts.face(fonts.SANS, 600).width(label, size) + 10 + 14 + 8 + 12
        self.add(
            f'<rect x="{x + 0.5:g}" y="{y + 0.5:g}" width="{width - 1:.2f}" height="{h - 1}" rx="{h / 2 - 0.5:g}" '
            f'fill="{tn.tile}" stroke="{tn.stroke}" stroke-width="1"/>',
            front=True,
        )
        self.icon(icon, x + 10, y + 7, 14, tn.fg, 2)
        self.text(label, x + 10 + 14 + 8, y + 18.5, size, self.t.text, 600)
        return width

    def card(
        self,
        box: Box,
        label: str,
        icon: str,
        tone: str = "neutral",
        dashed: bool = False,
        emphasis: bool | None = None,
    ) -> None:
        tn = self.t.tones[tone]
        strong = tone != "neutral" if emphasis is None else emphasis
        stroke = tn.stroke if strong else self.t.card_stroke
        dash = ' stroke-dasharray="5 4"' if dashed else ""
        self.add(
            f'<rect x="{box.x + 0.5:g}" y="{box.y + 0.5:g}" width="{box.w - 1:g}" height="{box.h - 1:g}" '
            f'rx="{theme.CARD_R}" fill="{self.t.card}" stroke="{stroke}" stroke-width="1"{dash}/>',
            front=True,
        )
        tx = box.x + theme.PAD
        ty = box.cy - theme.TILE / 2
        self.add(
            f'<rect x="{tx:g}" y="{ty:g}" width="{theme.TILE}" height="{theme.TILE}" rx="{theme.TILE_R}" '
            f'fill="{tn.tile}"/>',
            front=True,
        )
        off = (theme.TILE - theme.ICON) / 2
        self.icon(icon, tx + off, ty + off, theme.ICON, tn.fg, 2)
        text_x = tx + theme.TILE + theme.GAP
        room = box.right - theme.PAD - text_x
        width = fonts.face(fonts.SANS, 600).width(label, theme.LABEL_SIZE)
        if width <= room:
            self.text(label, text_x, box.cy + 4.5, theme.LABEL_SIZE, self.t.text, 600)
            return
        first, second = self._wrap(label, room)  # a long label takes two lines
        self.text(first, text_x, box.cy - 2, theme.LABEL_SIZE, self.t.text, 600)
        self.text(second, text_x, box.cy + 15, theme.LABEL_SIZE, self.t.text, 600)

    def vcard(
        self,
        box: Box,
        label: str,
        icon: str,
        tone: str = "neutral",
        dashed: bool = False,
        emphasis: bool | None = None,
        sub: str | None = None,
    ) -> None:
        """A tall card: icon tile on top, one or two centered label lines below."""
        tn = self.t.tones[tone]
        strong = tone != "neutral" if emphasis is None else emphasis
        stroke = tn.stroke if strong else self.t.card_stroke
        dash = ' stroke-dasharray="5 4"' if dashed else ""
        self.add(
            f'<rect x="{box.x + 0.5:g}" y="{box.y + 0.5:g}" width="{box.w - 1:g}" height="{box.h - 1:g}" '
            f'rx="{theme.CARD_R}" fill="{self.t.card}" stroke="{stroke}" stroke-width="1"{dash}/>',
            front=True,
        )
        tx = box.cx - theme.TILE / 2
        ty = box.y + theme.PAD
        self.add(
            f'<rect x="{tx:g}" y="{ty:g}" width="{theme.TILE}" height="{theme.TILE}" rx="{theme.TILE_R}" '
            f'fill="{tn.tile}"/>',
            front=True,
        )
        off = (theme.TILE - theme.ICON) / 2
        self.icon(icon, tx + off, ty + off, theme.ICON, tn.fg, 2)
        lines = self._wrap(label, box.w - 2 * theme.PAD)
        top = ty + theme.TILE + 12
        for i, line in enumerate(lines):
            self.text(line, box.cx, top + 12 + i * 17, theme.LABEL_SIZE, self.t.text, 600, anchor="middle")
        if sub:
            self.text(sub, box.cx, top + 12 + len(lines) * 17 + 1, 12, self.t.muted, 500, anchor="middle")

    def _wrap(self, label: str, room: float) -> list[str]:
        face = fonts.face(fonts.SANS, 600)
        if face.width(label, theme.LABEL_SIZE) <= room:
            return [label]
        words = label.split(" ")
        for cut in range(1, len(words)):
            first, second = " ".join(words[:cut]), " ".join(words[cut:])
            if face.width(first, theme.LABEL_SIZE) <= room and face.width(second, theme.LABEL_SIZE) <= room:
                return [first, second]
        raise ValueError(f"label {label!r} does not fit in {room:.0f}px on two lines")

    def tile(self, x: float, y: float, icon: str, tone: str = "neutral", size: float = theme.TILE) -> None:
        """A bare icon tile (no card), for dense strips such as six gates in a row."""
        tn = self.t.tones[tone]
        self.add(
            f'<rect x="{x:g}" y="{y:g}" width="{size:g}" height="{size:g}" rx="{theme.TILE_R}" fill="{tn.tile}"/>',
            front=True,
        )
        off = (size - theme.ICON) / 2
        self.icon(icon, x + off, y + off, theme.ICON, tn.fg, 2)

    def caption(self, value: str, x: float, y: float, anchor: str = "middle") -> None:
        """Small muted text under or beside an element (a label, never on a connector)."""
        self.text(value, x, y, 12, self.t.muted, 500, anchor=anchor)

    # ------------------------------------------------------------------ connectors

    def arrow(
        self,
        points: list[tuple[float, float]],
        dashed: bool = False,
        color: str | None = None,
        head: bool = True,
    ) -> None:
        color = color or self.t.edge
        pts = [(snap(x), snap(y)) for x, y in points]
        if head:
            (x0, y0), (x1, y1) = pts[-2], pts[-1]
            length = math.hypot(x1 - x0, y1 - y0)
            ux, uy = (x1 - x0) / length, (y1 - y0) / length
            tip = (x1, y1)
            pts[-1] = (x1 - ux * (ARROW_LEN - 1), y1 - uy * (ARROW_LEN - 1))
        d = [f"M{pts[0][0]:g} {pts[0][1]:g}"]
        for i in range(1, len(pts) - 1):
            (ax, ay), (bx, by), (cx, cy) = pts[i - 1], pts[i], pts[i + 1]
            r = min(CORNER, math.hypot(bx - ax, by - ay) / 2, math.hypot(cx - bx, cy - by) / 2)
            l1, l2 = math.hypot(bx - ax, by - ay), math.hypot(cx - bx, cy - by)
            p1 = (bx - (bx - ax) / l1 * r, by - (by - ay) / l1 * r)
            p2 = (bx + (cx - bx) / l2 * r, by + (cy - by) / l2 * r)
            d.append(f"L{p1[0]:.2f} {p1[1]:.2f}Q{bx:g} {by:g} {p2[0]:.2f} {p2[1]:.2f}")
        d.append(f"L{pts[-1][0]:.2f} {pts[-1][1]:.2f}")
        dash = ' stroke-dasharray="5 4"' if dashed else ""
        self.add(
            f'<path d="{"".join(d)}" fill="none" stroke="{color}" stroke-width="1.5" stroke-linecap="butt" '
            f'stroke-linejoin="round"{dash}/>'
        )
        if head:
            tx, ty = tip
            px, py = -uy, ux
            bx, by = tx - ux * ARROW_LEN, ty - uy * ARROW_LEN
            self.add(
                f'<path d="M{tx:.2f} {ty:.2f}L{bx + px * ARROW_HALF:.2f} {by + py * ARROW_HALF:.2f}'
                f'L{bx - px * ARROW_HALF:.2f} {by - py * ARROW_HALF:.2f}Z" fill="{color}"/>'
            )

    # ------------------------------------------------------------------ output

    def svg(self) -> str:
        m = self.margin
        w, h = self.w + 2 * m, self.h + 2 * m
        aria = f' role="img" aria-label="{escape(self.label)}"' if self.label else ""
        body = "".join(self._back) + "".join(self._front)
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:g}" height="{h:g}" viewBox="0 0 {w:g} {h:g}"{aria}>'
            f'<g transform="translate({m:g} {m:g})">{body}</g></svg>\n'
        )
