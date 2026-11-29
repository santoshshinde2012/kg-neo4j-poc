"""Copy the saved outputs into docs/walkthrough.md, so the page always shows exactly what the last real run printed.

The page marks each place with a comment above a code fence:

    <!-- output: 17-ask-answered -->     the whole file examples/walkthrough/output/17-ask-answered.txt
    <!-- trace: 6 -->                    query 6 of the saved `ask --trace` run
    <!-- trace: 6 summary -->            only its parameters and row count

and each generated part sits between two comments, built from the real manual file and the saved outputs by
scripts/walkthrough_trace.py:

    <!-- generated: trace-table -->     the step table that follows one document from file to cited answer
    <!-- generated: passages-table -->  every passage with its id, source lines and text
    <!-- generated: manual-numbered --> the manual with line numbers
    <!-- generated: v2-diff -->         the real difference between the version 1 and version 2 manuals
    <!-- /generated -->

`scripts/capture_walkthrough.sh` runs this after a capture. `--check` reports a difference without writing.
"""

from __future__ import annotations

import re
import sys
from collections.abc import Callable
from pathlib import Path

import walkthrough_trace as wt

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


_GENERATED = re.compile(r"(<!-- generated: ([\w-]+) -->\n)(.*?)(\n<!-- /generated -->)", re.DOTALL)


def generators() -> dict[str, Callable[[], str]]:
    trace = wt.load()
    return {
        "trace-table": lambda: wt.trace_table(trace),
        "passages-table": lambda: wt.passages_block(trace),
        "manual-numbered": lambda: wt.numbered_manual(trace),
        "v2-diff": wt.manual_diff,
    }


def render(text: str) -> str:
    def fill(m: re.Match[str]) -> str:
        kind, spec = m.group(2), m.group(3)
        body = saved_output(spec) if kind == "output" else trace_block(spec)
        return f"{m.group(1)}{body}{m.group(5)}"

    def generate(m: re.Match[str]) -> str:
        return f"{m.group(1)}{make[m.group(2)]()}{m.group(4)}"

    make = generators()
    return _GENERATED.sub(generate, _FENCE.sub(fill, text))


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
