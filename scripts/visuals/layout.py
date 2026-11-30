"""Sizes and connector helpers shared by the section figures."""

from __future__ import annotations

from .canvas import Box, Canvas

W = 980


def hline(c: Canvas, a: Box, b: Box, **kw: object) -> None:
    c.arrow([(a.right, a.cy), (b.x, b.cy)], **kw)  # type: ignore[arg-type]


def fan(c: Canvas, src: Box, lane: float, targets: list[tuple[Box, str | None]]) -> None:
    """One shared trunk from `src`, then a branch to each target. A tone name makes that branch dashed and colored."""
    c.arrow([(src.right, src.cy), (lane, src.cy)], head=False)
    for box, tone in targets:
        color = c.t.tones[tone].fg if tone else None
        if abs(box.cy - src.cy) < 1:
            c.arrow([(lane, src.cy), (box.x, box.cy)], dashed=bool(tone), color=color)
        else:
            c.arrow([(lane, src.cy), (lane, box.cy), (box.x, box.cy)], dashed=bool(tone), color=color)
