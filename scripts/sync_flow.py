"""Copy the saved outputs into the flow guides in docs/flow/, so each guide shows what the last real run printed.

A guide marks each place with a comment above a code fence:

    <!-- output: s5-build -->        the whole file examples/flow/output/s5-build.txt

`scripts/capture_flow.sh` runs this after a capture. `--check` reports a difference without writing.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GUIDES = ROOT / "docs" / "flow"
WALKTHROUGH = ROOT / "docs" / "document-walkthrough.md"
OUTPUT = ROOT / "examples" / "flow" / "output"

FENCE = re.compile(r"(<!-- output: ([\w-]+) -->\n```\w*\n)(.*?)(\n```)", re.DOTALL)


def saved_output(name: str) -> str:
    return (OUTPUT / f"{name}.txt").read_text(encoding="utf-8").rstrip("\n")


def render(text: str) -> str:
    return FENCE.sub(lambda m: f"{m.group(1)}{saved_output(m.group(2))}{m.group(4)}", text)


def main(argv: list[str]) -> int:
    check = "--check" in argv
    stale = []
    for guide in [*sorted(GUIDES.glob("*.md")), *sorted(GUIDES.glob("*/*.md")), WALKTHROUGH]:
        text = guide.read_text(encoding="utf-8")
        fresh = render(text)
        if fresh != text:
            stale.append(str(guide.relative_to(GUIDES)) if guide != WALKTHROUGH else guide.name)
            if not check:
                guide.write_text(fresh, encoding="utf-8")
    if stale and check:
        print("out of date: " + ", ".join(stale))
        return 1
    print(("updated " + ", ".join(stale)) if stale else "the guides already match the saved outputs")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
