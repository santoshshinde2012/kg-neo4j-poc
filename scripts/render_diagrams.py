"""Draw the README figures in code: logo, social preview, use case and architecture.

Each figure is written as light and dark SVG plus a 2x PNG in docs/images (the README picks one with <picture>).
Icons are Tabler (MIT) and fonts are Inter (SIL OFL), both vendored in assets/vendor and outlined into the SVG, so
the output is identical on every machine.

    uv run --with fonttools python scripts/render_diagrams.py

Needs `rsvg-convert` (brew install librsvg) for the PNGs.
"""

from __future__ import annotations

from visuals import figures, output


def main() -> None:
    written = []
    written += output.write_single("logo", figures.logo())
    written += output.write_single("social-preview", figures.social_preview())
    written += output.write_themed("use-case", figures.use_case)
    written += output.write_themed("architecture", figures.architecture)
    print("wrote", " ".join(p.name for p in written))


if __name__ == "__main__":
    main()
