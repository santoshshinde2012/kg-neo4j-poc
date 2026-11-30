"""Copy the saved outputs into docs/one-pdf-journey.md, so the document shows what the last real run printed.

The document marks each place with a comment above a code fence:

    <!-- output: j05-build -->        the whole file examples/one-pdf/output/j05-build.txt

`scripts/capture_one_pdf.sh` runs this after a capture. `--check` reports a difference without writing.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOC = ROOT / "docs" / "one-pdf-journey.md"
OUTPUT = ROOT / "examples" / "one-pdf" / "output"

FENCE = re.compile(r"(<!-- output: ([\w-]+) -->\n```\w*\n)((?:(?!```)[^\n]*\n)*)(```)")


def saved_output(name: str) -> str:
    return (OUTPUT / f"{name}.txt").read_text(encoding="utf-8").rstrip("\n")


def render(text: str) -> str:
    return FENCE.sub(lambda m: f"{m.group(1)}{saved_output(m.group(2))}\n{m.group(4)}", text)


def main(argv: list[str]) -> int:
    text = DOC.read_text(encoding="utf-8")
    fresh = render(text)
    if fresh == text:
        print("the document already matches the saved outputs")
        return 0
    if "--check" in argv:
        print("out of date: docs/one-pdf-journey.md")
        return 1
    DOC.write_text(fresh, encoding="utf-8")
    print("updated docs/one-pdf-journey.md")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
