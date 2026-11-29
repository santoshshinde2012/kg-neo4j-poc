"""Copy the saved outputs into docs/walkthrough.md, so the page always shows exactly what the last real run printed.

The page marks each place with a comment above a code fence:

    <!-- output: 17-ask-answered -->     the whole file examples/walkthrough/output/17-ask-answered.txt
    <!-- trace: 6 -->                    query 6 of the saved `ask --trace` run
    <!-- trace: 6 summary -->            only its parameters and row count

`scripts/capture_walkthrough.sh` runs this after a capture. `--check` reports a difference without writing.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOC = ROOT / "docs" / "walkthrough.md"
OUTPUT = ROOT / "examples" / "walkthrough" / "output"
TRACE = OUTPUT / "19-ask-trace.txt"

_FENCE = re.compile(r"(<!-- (output|trace): ([^>]+?) -->\n```\w*\n)(.*?)(\n```)", re.DOTALL)


def saved_output(name: str) -> str:
    return (OUTPUT / f"{name}.txt").read_text(encoding="utf-8").rstrip("\n")


def trace_block(spec: str) -> str:
    """One query of the saved trace: `N` is all of it, `N summary` is its parameters and row count."""
    number, _, mode = spec.partition(" ")
    text = TRACE.read_text(encoding="utf-8")
    match = re.search(rf"^\[{re.escape(number)}\]\n(.*?)(?:\n\n|\Z)", text, re.DOTALL | re.MULTILINE)
    if match is None:
        raise SystemExit(f"query {number} is not in {TRACE.relative_to(ROOT)}")
    lines = match.group(1).splitlines()
    if mode == "summary":
        lines = [ln for ln in lines if ln.startswith(("parameters:", "rows:"))]
    return "\n".join(lines)


def render(text: str) -> str:
    def fill(m: re.Match[str]) -> str:
        kind, spec = m.group(2), m.group(3)
        body = saved_output(spec) if kind == "output" else trace_block(spec)
        return f"{m.group(1)}{body}{m.group(5)}"

    return _FENCE.sub(fill, text)


def main(argv: list[str]) -> int:
    current = DOC.read_text(encoding="utf-8")
    updated = render(current)
    if updated == current:
        print("docs/walkthrough.md already matches the saved outputs")
        return 0
    if "--check" in argv:
        print("docs/walkthrough.md differs from the saved outputs; run scripts/sync_walkthrough.py")
        return 1
    DOC.write_text(updated, encoding="utf-8")
    print("docs/walkthrough.md updated from the saved outputs")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
