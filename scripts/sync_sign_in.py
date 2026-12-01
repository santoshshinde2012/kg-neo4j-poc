"""Copy the saved outputs of the sign-in capture into docs/sign-in-walkthrough.md.

The page marks each place with a comment above a code fence:

    <!-- output: s06-risk -->        the whole file examples/sign-in/output/s06-risk.txt

`scripts/capture_sign_in.sh` runs this after a capture. `--check` reports a difference without writing.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGE = ROOT / "docs" / "sign-in-walkthrough.md"
OUTPUT = ROOT / "examples" / "sign-in" / "output"

FENCE = re.compile(r"(<!-- output: ([\w-]+) -->\n```\w*\n)(.*?)(\n```)", re.DOTALL)


def saved_output(name: str) -> str:
    return (OUTPUT / f"{name}.txt").read_text(encoding="utf-8").rstrip("\n")


def render(text: str) -> str:
    return FENCE.sub(lambda m: f"{m.group(1)}{saved_output(m.group(2))}{m.group(4)}", text)


def main(argv: list[str]) -> int:
    text = PAGE.read_text(encoding="utf-8")
    fresh = render(text)
    if fresh == text:
        print("the sign-in walkthrough already matches the saved outputs")
        return 0
    if "--check" in argv:
        print("out of date: docs/sign-in-walkthrough.md")
        return 1
    PAGE.write_text(fresh, encoding="utf-8")
    print("updated docs/sign-in-walkthrough.md")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
