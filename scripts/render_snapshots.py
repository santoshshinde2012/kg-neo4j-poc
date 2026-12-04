"""Render the terminal snapshots and findings tables from the real files in results/.

Nothing is typed in by hand: every number comes from results/sample-demo-output.txt, results/full-run-output.txt or
results/walkthrough/. Terminals are drawn as SVG (text outlined from JetBrains Mono, so no font is needed) in one
window frame with one theme, plus a 2x PNG. The findings tables are written to results/findings.md, and a unit test
checks that the README and the docs pages it links contain them verbatim.

    uv run python scripts/render_snapshots.py
"""

from __future__ import annotations

import ast
import json
import re
from datetime import datetime
from pathlib import Path

from visuals import fonts, output
from visuals.canvas import Canvas
from visuals.theme import DARK

ROOT = Path(__file__).resolve().parent.parent
# The last line of a pytest run, with or without deselected or skipped tests: "1286 passed, 4 deselected in 71.32s".
PYTEST_RESULT = re.compile(r"\d+ passed(?:, \d+ (?:deselected|skipped))* in ")
RESULTS = ROOT / "results"
WALK = RESULTS / "walkthrough"
OUT = ROOT / "docs" / "images"

GATES = (
    "document-coverage",
    "review-queue",
    "graph-integrity",
    "evidence-alignment",
    "retrieval-visibility",
    "golden-questions",
)

# One terminal theme (GitHub dark) for every snapshot, readable on both GitHub themes.
BG = "#0D1117"
BAR = "#161B22"
BORDER = "#30363D"
FG = "#E6EDF3"
DIM = "#8D96A0"
GREEN = "#3FB950"
RED = "#F85149"
FONT_SIZE = 13
LINE_H = 20
PAD_X = 24
PAD_TOP = 16
PAD_BOTTOM = 20
BAR_H = 40


def wrap_term(lines: list[str], width: int) -> list[str]:
    out: list[str] = []
    for line in lines:
        if len(line) <= width:
            out.append(line)
            continue
        indent = "    " if line.startswith(("    ", "  - ", "$ ", "    --")) else "  "
        buf = line
        first = True
        while len(buf) > width:
            cut = buf.rfind(" ", 0, width)
            if cut < width // 2:
                cut = width
            out.append(buf[:cut])
            buf = ("" if first and buf.startswith("$ ") else indent) + buf[cut:].lstrip()
            first = False
        out.append(buf)
    return out


def line_style(text: str) -> tuple[str, int]:
    """Color and font weight for one output line."""
    if text.startswith("$ "):
        return FG, 600
    head = text.lstrip()  # gate lines are indented under "validation:"
    if head.startswith("[FAIL]") or "NOT activated" in text:
        return RED, 400
    if (
        "PASSED" in text
        or "passed" in text
        or "Success" in text
        or head.startswith("[PASS]")
        or "activated:" in text
        or (text.startswith("====") and "failed" not in text.lower())
    ):
        return GREEN, 400
    if text.startswith(("-- Q", "==>", "Unchecked:", "Note:", "shape:")):
        return DIM, 400
    return FG, 400


def terminal(lines: list[str], name: str, title: str, width_chars: int, out: Path = OUT) -> list[Path]:
    """A dark terminal window: traffic lights, a centered title, JetBrains Mono output."""
    mono = fonts.face(fonts.MONO, 400)
    lines = wrap_term(lines, width_chars)
    char_w = mono.advance("M", FONT_SIZE)
    width = round(char_w * width_chars + PAD_X * 2)
    height = BAR_H + PAD_TOP + LINE_H * len(lines) + PAD_BOTTOM
    c = Canvas(width, height, DARK, margin=1, label=f"Terminal output: {title}")
    c.add(f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="12" fill="{BG}" stroke="{BORDER}"/>')
    c.add(
        f'<path d="M0.5 {BAR_H}V12.5A12 12 0 0 1 12.5 0.5H{width - 12.5}A12 12 0 0 1 {width - 0.5} 12.5V{BAR_H}Z" '
        f'fill="{BAR}"/><path d="M0.5 {BAR_H - 0.5}H{width - 0.5}" stroke="{BORDER}"/>'
    )
    for i, color in enumerate(("#FF5F56", "#FFBD2E", "#27C93F")):
        c.add(f'<circle cx="{20 + i * 20}" cy="{BAR_H / 2:g}" r="6" fill="{color}"/>')
    c.text(title, width / 2, BAR_H / 2 + 4, 12, DIM, 500, anchor="middle")
    y = BAR_H + PAD_TOP + 14
    for text in lines:
        color, weight = line_style(text)
        if text.startswith("$ "):
            c.text("$", PAD_X, y, FONT_SIZE, DIM, 400, fonts.MONO)
            c.text(text[2:], PAD_X + char_w * 2, y, FONT_SIZE, color, weight, fonts.MONO)
        elif text.strip():
            c.text(text, PAD_X, y, FONT_SIZE, color, weight, fonts.MONO)
        y += LINE_H
    return output.write_single(name, c, out)


def _summarize_coverage(raw: list[str]) -> list[str]:
    """Replace each long per-file coverage table with one line holding its TOTAL percentage."""
    out: list[str] = []
    in_table = False
    totals = 0
    for line in raw:
        if line.startswith("=") and "tests coverage" in line:
            in_table = True
            continue
        if in_table and line.startswith("TOTAL"):
            label = "coverage (unit)" if totals == 0 else "coverage (unit + integration)"
            out.append(f"{label:<30}{line.split()[-1]}")
            totals += 1
            continue
        if in_table and not PYTEST_RESULT.search(line):
            continue
        in_table = False
        out.append(line)
    return out


def test_summary_lines(elapsed: int) -> list[str]:
    raw = (RESULTS / "full-run-output.txt").read_text().splitlines()
    keep: list[str] = ["$ ./run.sh test"]
    for line in _summarize_coverage(raw):
        if line.startswith("$ "):
            if line.strip() == "$ ./run.sh test" and keep[-1] == "$ ./run.sh test":
                continue
            keep.append(line)
            continue
        if line.startswith(
            (
                "platform ",
                "cachedir",
                "rootdir",
                "configfile",
                "collecting",
                "plugins",
                " Container ",
                "ELAPSED=",
            )
        ):
            continue
        if " Creating " in line or " Created " in line or " Starting " in line or " Started " in line:
            continue
        if " Waiting " in line or " Healthy " in line:
            continue
        if line.startswith("...."):
            continue  # unit-test dots; the summary line below is enough
        if line.startswith("tests/") and (" PASSED" in line or " SKIPPED" in line):
            word = " PASSED" if " PASSED" in line else " SKIPPED"
            name, _, rest = line.partition(word)
            short = name.rsplit("::", 1)[-1]
            keep.append(f"{short}{word}{rest}")
            continue
        keep.append(line)
    # drop trailing blanks
    while keep and not keep[-1].strip():
        keep.pop()
    keep.append(f"total elapsed: {elapsed} s")
    WALK.mkdir(parents=True, exist_ok=True)
    (WALK / "test-run.txt").write_text("\n".join(keep) + "\n", encoding="utf-8")
    return keep


def parse_demo(text: str) -> dict[str, object]:
    releases: list[dict[str, object]] = []
    current: dict[str, object] | None = None
    for line in text.splitlines():
        if m := re.match(r"release (R\d+)\s+dataset=(.+)\s+schema=(\S+)", line):
            if current:
                releases.append(current)
            current = {
                "id": m.group(1),
                "dataset": m.group(2).strip(),
                "schema": m.group(3),
                "gates": {},
                "activated": False,
            }
        elif current is not None and (m := re.match(r"\s+counts\s+(\{.*\})", line)):
            current["counts"] = ast.literal_eval(m.group(1))
        elif current is not None and (m := re.match(r"\s+\[(PASS|FAIL|WARN)\] (\S+)\s+(.*)", line)):
            gates = current.setdefault("gates", {})
            assert isinstance(gates, dict)
            gates[m.group(2)] = {"result": m.group(1), "detail": m.group(3).strip()}
        elif current is not None and "activated: readers now use" in line:
            current["activated"] = True
        elif current is not None and "NOT activated" in line:
            current["activated"] = False
    if current:
        releases.append(current)

    questions: list[dict[str, str]] = []
    pending_q = ""
    for line in text.splitlines():
        if line.startswith("Q: "):
            pending_q = line[3:]
        elif line.startswith("Status: ") and pending_q:
            questions.append({"question": pending_q, "status": line[len("Status: ") :]})
            pending_q = ""

    def temp_for(release_id: str) -> str | None:
        block = False
        for line in text.splitlines():
            if f"Status: answered (release {release_id})" in line:
                block = True
                continue
            if block and "Home Oven 600:" in line:
                m = re.search(r"Home Oven 600: ([\d.]+ °C)", line)
                return m.group(1) if m else None
            if block and line.startswith(("-- ", "==>", "Q: ")) and "Home Oven 600:" not in line:
                block = False
        return None

    rollback = "active release: R0001 (was R0003)" in text
    return {
        "releases": releases,
        "questions": questions,
        "home_oven_temperature": {r["id"]: temp_for(str(r["id"])) for r in releases},
        "rollback_restored": rollback,
    }


def build_summary() -> dict[str, object]:
    demo = (RESULTS / "sample-demo-output.txt").read_text()
    parsed = parse_demo(demo)
    elapsed = 0
    full = RESULTS / "full-run-output.txt"
    if full.is_file() and "ELAPSED=" in full.read_text():
        elapsed = int(full.read_text().split("ELAPSED=")[-1].strip())
    unit = integration = ""
    for line in full.read_text().splitlines() if full.is_file() else []:
        if PYTEST_RESULT.match(line) and "====" not in line:
            unit = line.strip()
        if PYTEST_RESULT.search(line) and line.startswith("===="):
            integration = re.sub(r"=+", "", line).strip()
    ruff_files = mypy_files = ""
    for line in full.read_text().splitlines() if full.is_file() else []:
        if "already formatted" in line:
            ruff_files = line.strip()
        if "no issues found" in line:
            mypy_files = line.strip()
    summary = {
        "captured_on": datetime.now().astimezone().strftime("%Y-%m-%d (%Z)"),
        "unit": unit,
        "integration": integration,
        "elapsed_s": elapsed,
        "ruff_format": ruff_files,
        "mypy": mypy_files,
        **parsed,
    }
    (RESULTS / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def findings_markdown(summary: dict[str, object]) -> str:
    """The three findings tables the README shows, as plain Markdown (native, searchable, dark-mode safe)."""
    releases = summary["releases"]
    questions = summary["questions"]
    assert isinstance(releases, list)
    assert isinstance(questions, list)
    by_id = {r["id"]: r for r in releases}
    rows = ["| Gate | R0001 (v1) | R0002 (stale fault) | R0003 (v2) |", "|---|:---:|:---:|:---:|"]
    for name in GATES:
        cells = []
        for rid in ("R0001", "R0002", "R0003"):
            ok = by_id[rid]["gates"][name]["result"] == "PASS"
            cells.append("pass" if ok else "**FAIL**")
        rows.append(f"| `{name}` | {' | '.join(cells)} |")
    gates = "\n".join(rows)

    labels = [
        "Which, no rate",
        "Rate, no context",
        "Rate, region and accessory",
        "What the manual says",
        "Cross-page PDF row",
        "Empty graph result",
        "Ambiguous name",
    ]
    qrows = ["| Question | Status |", "|---|---|"]
    for label, item in zip(labels, questions[:7], strict=True):
        status = str(item["status"]).partition(" (release ")[0]
        qrows.append(f"| {label} | `{status}` |")
    asked = "\n".join(qrows)

    counts = releases[0]["counts"]
    crows = [
        "| What dataset v1 produced | Count |",
        "|---|---:|",
        f"| Use instructions published | {counts['instructions']} |",
        f"| Passages indexed | {counts['passages']} |",
        f"| Rows held for review | {counts['held_for_review']} |",
        f"| Unsupported files reported | {counts['unsupported']} |",
    ]
    ingest = "\n".join(crows)
    return (
        "<!-- generated by scripts/render_snapshots.py from results/sample-demo-output.txt; do not edit -->\n\n"
        f"### Release gates\n\n{gates}\n\n### Seven questions against R0001\n\n{asked}\n\n"
        f"### Dataset v1\n\n{ingest}\n"
    )


def release_terminal() -> list[str]:
    listing = (WALK / "release-list.txt").read_text().splitlines()
    ask = (WALK / "ask-rate-context.txt").read_text().splitlines()
    lines = ["$ ./run.sh release list"]
    lines.extend(listing)
    lines.append(
        '$ ./run.sh ask "Which appliances can cook Chicken wings in Convection mode, and at what temperature?" \\'
    )
    lines.append('    --region EU --accessory "Wire rack"')
    # drop the long Unchecked line so the snapshot stays readable
    lines.extend(line for line in ask if not line.startswith("Unchecked:"))
    return lines


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    WALK.mkdir(parents=True, exist_ok=True)
    summary = build_summary()
    elapsed_s = summary["elapsed_s"]
    if not isinstance(elapsed_s, int):
        raise TypeError("elapsed_s must be an int")
    tests = [
        re.sub(r"=+", "", line).strip() if line.startswith("=") else line
        for line in test_summary_lines(elapsed_s)
        if " PASSED" not in line
        and " SKIPPED" not in line
        and "SKIPPED [" not in line
        and "short test summary info" not in line
        and "test session starts" not in line
        and line.strip()
    ]
    written = terminal(tests, "test-summary", "./run.sh test", 76)
    written += terminal(release_terminal(), "ask-output", "./run.sh ask", 112)
    (RESULTS / "findings.md").write_text(findings_markdown(summary), encoding="utf-8")
    print("wrote", " ".join(p.name for p in written), "and results/findings.md")


if __name__ == "__main__":
    main()
