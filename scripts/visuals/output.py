"""Write each figure as light and dark SVG plus a crisp 2x PNG."""

from __future__ import annotations

import shutil
import subprocess
from collections.abc import Callable
from pathlib import Path

from .canvas import Canvas
from .theme import THEMES, Theme

IMAGES = Path(__file__).resolve().parents[2] / "docs" / "images"

# Figures whose name starts with one of these go in that folder, beside the screenshots of the same page.
FOLDERS = ("one-pdf", "sign-in")


def folder_for(name: str, out: Path = IMAGES) -> Path:
    """The folder a figure is written to: its own folder when it has one, otherwise ``out`` itself."""
    return out / next((f for f in FOLDERS if name == f or name.startswith(f + "-")), "")


def to_png(svg: Path, scale: int = 2) -> Path:
    png = svg.with_suffix(".png")
    exe = shutil.which("rsvg-convert")
    if exe is None:
        raise SystemExit("rsvg-convert is required for PNG output (brew install librsvg)")
    subprocess.run([exe, "-z", str(scale), "-o", str(png), str(svg)], check=True)  # noqa: S603  (fixed argv, our own files)
    return png


def write_themed(name: str, build: Callable[[Theme], Canvas], out: Path = IMAGES) -> list[Path]:
    """`name-light.svg/png` and `name-dark.svg/png`; the README picks one with <picture>."""
    out = folder_for(name, out)
    out.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for palette in THEMES:
        svg = out / f"{name}-{palette.name}.svg"
        svg.write_text(build(palette).svg())
        written += [svg, to_png(svg)]
    return written


def write_single(name: str, canvas: Canvas, out: Path = IMAGES) -> list[Path]:
    out.mkdir(parents=True, exist_ok=True)
    svg = out / f"{name}.svg"
    svg.write_text(canvas.svg())
    return [svg, to_png(svg)]
