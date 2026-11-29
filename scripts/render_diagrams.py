"""Draw the README figures in code: logo, social preview, use case, architecture and the section figures.

Each figure is written as light and dark SVG plus a 2x PNG in docs/images (the README picks one with <picture>).
Icons are Tabler (MIT) and fonts are Inter (SIL OFL), both vendored in assets/vendor and outlined into the SVG, so
the output is identical on every machine.

    uv run python scripts/render_diagrams.py

Needs `rsvg-convert` (brew install librsvg) for the PNGs.
"""

from __future__ import annotations

from visuals import diagrams, figures, output


def main() -> None:
    written = []
    written += output.write_single("logo", figures.logo())
    written += output.write_single("social-preview", figures.social_preview())
    written += output.write_themed("use-case", figures.use_case)
    written += output.write_themed("architecture", figures.architecture)
    for name, build in diagrams.FIGURES.items():
        written += output.write_themed(name, build)
    print("wrote", " ".join(p.name for p in written))


if __name__ == "__main__":
    main()
