"""Outline text into SVG paths so a figure looks the same everywhere, with no font installed.

Inter (SIL OFL 1.1) is used for labels and JetBrains Mono (SIL OFL 1.1) for code; both are vendored under
assets/vendor/fonts with their licenses. Needs `fonttools`, a dev dependency, so run scripts with `uv run python ...`.
"""

from __future__ import annotations

from functools import cache
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

FONT_DIR = Path(__file__).resolve().parents[2] / "assets" / "vendor" / "fonts"
SANS = "inter"
MONO = "jbm"


def _num(value: float) -> str:
    return f"{value:.2f}".rstrip("0").rstrip(".")


class Face:
    def __init__(self, path: Path) -> None:
        self.file = path
        self._tt = TTFont(path)
        self._glyphs = self._tt.getGlyphSet()
        self._cmap = self._tt.getBestCmap()
        self._upm = self._tt["head"].unitsPerEm
        self._hmtx = self._tt["hmtx"]

    def _glyph(self, char: str) -> str:
        return str(self._cmap.get(ord(char)) or self._cmap[ord("?")])

    def advance(self, char: str, size: float) -> float:
        return float(float(self._hmtx[self._glyph(char)][0]) * size / self._upm)

    def width(self, text: str, size: float) -> float:
        return sum(self.advance(c, size) for c in text)

    def path(self, text: str, x: float, y: float, size: float) -> str:
        """SVG path data for `text` with its baseline at y and its left edge at x."""
        scale = size / self._upm
        parts: list[str] = []
        cursor = x
        for char in text:
            name = self._glyph(char)
            pen = SVGPathPen(self._glyphs, ntos=_num)
            self._glyphs[name].draw(TransformPen(pen, (scale, 0, 0, -scale, cursor, y)))
            data = pen.getCommands()
            if data:
                parts.append(data)
            cursor += self.advance(char, size)
        return "".join(parts)


@cache
def face(family: str = SANS, weight: int = 600) -> Face:
    name = f"{family}-latin-{weight}-normal.woff"
    return Face(FONT_DIR / name)
