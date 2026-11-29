"""Draw the walkthrough's key terminal steps as images, from the output saved by scripts/capture_walkthrough.sh.

Each image is the real command line (from examples/walkthrough/output/steps.tsv) followed by its real saved output.
Nothing is typed in by hand. Images are SVG (text outlined, dark window) plus a 2x PNG, in docs/images/walkthrough/.

    uv run --with pillow python scripts/render_walkthrough_terminals.py
"""

from __future__ import annotations

import shlex
from pathlib import Path

import render_snapshots as snap

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "examples" / "walkthrough" / "output"
OUT = ROOT / "docs" / "images" / "walkthrough"
WIDTH = 112

# image name -> (terminal title, steps shown in order)
SNAPSHOTS: dict[str, tuple[str, tuple[str, ...]]] = {
    "term-seed": ("./run.sh seed", ("05-seed",)),
    "term-ask-answered": ("./run.sh ask", ("17-ask-answered",)),
    "term-ask-refused": ("./run.sh ask", ("21-ask-no-evidence",)),
    "term-release-fail": ("./run.sh release build", ("23-release-build-bad",)),
    "term-rollback": ("./run.sh release rollback", ("28-release-rollback", "30-ask-after-rollback")),
}


def _commands() -> dict[str, list[str]]:
    rows = [line.split("\t") for line in (OUTPUT / "steps.tsv").read_text(encoding="utf-8").splitlines() if line]
    return {name: args for name, *args in rows}


def lines_for(steps: tuple[str, ...]) -> list[str]:
    commands = _commands()
    lines: list[str] = []
    for step in steps:
        lines.append("$ " + shlex.join(commands[step]))
        lines.extend((OUTPUT / f"{step}.txt").read_text(encoding="utf-8").rstrip("\n").splitlines())
    return lines


def optimize(path: Path) -> None:
    """Shrink a PNG to an 8-bit palette. A terminal window has few colors, so nothing visible changes."""
    from PIL import Image  # noqa: PLC0415

    with Image.open(path) as img:
        img.convert("RGB").quantize(colors=64, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).save(
            path, optimize=True
        )


def main() -> None:
    written: list[Path] = []
    for name, (title, steps) in SNAPSHOTS.items():
        written += snap.terminal(lines_for(steps), name, title, WIDTH, OUT)
    for path in written:
        if path.suffix == ".png":
            optimize(path)
    print("wrote", " ".join(p.name for p in written))


if __name__ == "__main__":
    main()
