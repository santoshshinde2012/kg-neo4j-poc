"""Tabler Icons (MIT, vendored in assets/vendor/tabler-icons) inlined into SVG.

Every icon is the same 24 px outline glyph, scaled uniformly, so stroke width and corner style stay consistent.
"""

from __future__ import annotations

import re
from functools import cache
from pathlib import Path

ICON_DIR = Path(__file__).resolve().parents[2] / "assets" / "vendor" / "tabler-icons"
_BODY = re.compile(r"<svg[^>]*>(.*)</svg>", re.S)
_BLANK = re.compile(r'<path[^>]*stroke="none"[^>]*/>')


@cache
def body(name: str) -> str:
    raw = (ICON_DIR / f"{name}.svg").read_text()
    match = _BODY.search(raw)
    if not match:
        raise ValueError(f"not an icon: {name}")
    inner = _BLANK.sub("", match.group(1))
    return " ".join(inner.split())


def glyph(name: str, x: float, y: float, size: float, color: str, stroke: float = 2.0) -> str:
    """The icon with its top-left corner at (x, y), `size` px wide, drawn in `color`."""
    scale = size / 24
    return (
        f'<g transform="translate({x:g} {y:g}) scale({scale:.5f})" fill="none" stroke="{color}" '
        f'stroke-width="{stroke:g}" stroke-linecap="round" stroke-linejoin="round">{body(name)}</g>'
    )
