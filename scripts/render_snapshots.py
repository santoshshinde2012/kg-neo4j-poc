"""Render the README result images from the real files in results/.

Nothing is typed in by hand: every number comes from results/sample-demo-output.txt,
results/full-run-output.txt or results/walkthrough/.

    uv run --with pillow python scripts/render_snapshots.py

Fonts: DejaVu Sans and DejaVu Sans Mono by default. Point FONT_SANS, FONT_SANS_BOLD and FONT_MONO at other
TTF files if they are not installed in the usual Linux or macOS places.
"""

from __future__ import annotations

import ast
import json
import os
import re
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results"
WALK = RESULTS / "walkthrough"
OUT = ROOT / "docs" / "images"

SANS = [
    os.environ.get("FONT_SANS"),
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/System/Library/Fonts/Supplemental/Arial.ttf",
]
SANS_BOLD = [
    os.environ.get("FONT_SANS_BOLD"),
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
]
MONO = [
    os.environ.get("FONT_MONO"),
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    "/System/Library/Fonts/Menlo.ttc",
]

CANVAS = (1100, 600)

INK = (31, 41, 55)
MUTED = (75, 85, 99)
RULE = (209, 213, 219)
GREEN = (21, 128, 61)
RED = (185, 28, 28)
BLUE = (29, 78, 216)
AMBER = (180, 83, 9)
WHITE = (255, 255, 255)

TERM_BG = (22, 27, 34)
TERM_FG = (230, 237, 243)
TERM_DIM = (139, 148, 158)
TERM_GREEN = (86, 211, 100)
TERM_CYAN = (121, 192, 255)
TERM_RED = (255, 123, 114)
TERM_AMBER = (227, 179, 65)

GATES = (
    "document-coverage",
    "review-queue",
    "graph-integrity",
    "evidence-alignment",
    "retrieval-visibility",
    "golden-questions",
)


def font(candidates: list[str | None], size: int) -> ImageFont.FreeTypeFont:
    for path in candidates:
        if path and Path(path).exists():
            return ImageFont.truetype(path, size)
    raise SystemExit(f"no usable font among {candidates}; set FONT_SANS, FONT_SANS_BOLD or FONT_MONO")


def wrap_term(lines: list[str], width: int) -> list[str]:
    out: list[str] = []
    for line in lines:
        if len(line) <= width:
            out.append(line)
            continue
        indent = "    " if line.startswith(("    ", "  - ", "$ ")) or line.startswith("    --") else "  "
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


def terminal(lines: list[str], dest: Path, width_chars: int | None = None) -> None:
    f = font(MONO, 17)
    line_h, pad = 26, 32
    width_chars = width_chars or max(len(x) for x in lines)
    lines = wrap_term(lines, width_chars)
    char_w = f.getlength("M")
    w = int(char_w * width_chars + pad * 2)
    h = line_h * len(lines) + pad * 2 + 24
    img = Image.new("RGB", (w, h), TERM_BG)
    d = ImageDraw.Draw(img)
    for i, color in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
        d.ellipse((pad + i * 26, 16, pad + i * 26 + 12, 28), fill=color)
    y = pad + 16
    for text in lines:
        color = TERM_FG
        if text.startswith("$ "):
            color = TERM_CYAN
        elif text.startswith("[FAIL]") or "NOT activated" in text:
            color = TERM_RED
        elif (
            "PASSED" in text
            or "passed" in text
            or "Success" in text
            or text.startswith("[PASS]")
            or "activated:" in text
            or (text.startswith("====") and "failed" not in text.lower())
        ):
            color = TERM_GREEN
        elif text.startswith(("-- Q", "==>", "Unchecked:", "Note:", "shape:")):
            color = TERM_DIM
        d.text((pad, y), text, font=f, fill=color)
        y += line_h
    img.save(dest, optimize=True)


def title(d: ImageDraw.ImageDraw, text: str, sub: str, _w: int) -> None:
    d.text((40, 30), text, font=font(SANS_BOLD, 28), fill=INK)
    d.text((40, 72), sub, font=font(SANS, 17), fill=MUTED)


def bar_chart(
    dest: Path,
    heading: str,
    sub: str,
    bars: list[tuple[str, float, str, tuple[int, int, int]]],
    note: str,
) -> None:
    label_f, val_f = font(SANS, 18), font(SANS_BOLD, 18)
    w, h = CANVAS
    label_w = 400
    val_w = 200
    plot_w = w - 40 - label_w - val_w - 40
    top = 130
    row_h = min(90, (h - top - 90) // len(bars))
    img = Image.new("RGB", (w, h), WHITE)
    d = ImageDraw.Draw(img)
    title(d, heading, sub, w)
    mx = max(v for _, v, _, _ in bars) or 1
    x0 = 40 + label_w
    d.line((x0, top - 12, x0, top + row_h * len(bars)), fill=RULE, width=2)
    for i, (label, value, text, color) in enumerate(bars):
        y = top + i * row_h
        pad_y = (row_h - 36) // 2
        d.text((40, y + pad_y + 6), label, font=label_f, fill=INK)
        bw = max(int(plot_w * value / mx), 0)
        if bw:
            d.rectangle((x0 + 2, y + pad_y, x0 + 2 + bw, y + pad_y + 36), fill=color)
        d.text((x0 + 2 + bw + 16, y + pad_y + 6), text, font=val_f, fill=INK)
    d.text((40, h - 52), note, font=font(SANS, 16), fill=MUTED)
    img.save(dest, optimize=True)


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
        if in_table and "passed in" not in line:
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
        if line.startswith("tests/") and " PASSED" in line:
            name, _, rest = line.rpartition(" PASSED")
            short = name.rsplit("::", 1)[-1]
            keep.append(f"{short} PASSED{rest}")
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
            if (
                block
                and (line.startswith("-- ") or line.startswith("==>") or line.startswith("Q: "))
                and "Home Oven 600:" not in line
            ):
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
        if re.match(r"\d+ passed in ", line) and "====" not in line:
            unit = line.strip()
        if "passed in" in line and line.startswith("===="):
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


def gate_table(summary: dict[str, object]) -> None:
    releases = summary["releases"]
    assert isinstance(releases, list)
    f, fb = font(SANS, 17), font(SANS_BOLD, 17)
    # wide enough for 3 releases + gate names
    w, h = 1100, 600
    img = Image.new("RGB", (w, h), WHITE)
    d = ImageDraw.Draw(img)
    title(
        d,
        "Release gates on the sample walk-through",
        "Source: results/sample-demo-output.txt. Review-queue is recorded, not blocking.",
        w,
    )
    cols = [40, 400, 620, 840]
    headers = ["Gate", "R0001 (v1)", "R0002 (fault)", "R0003 (v2)"]
    top = 140
    row_h = 52
    for x, head in zip(cols, headers, strict=True):
        d.text((x, top - 34), head, font=fb, fill=MUTED)
    d.line((40, top - 4, w - 40, top - 4), fill=RULE, width=2)
    by_id = {r["id"]: r for r in releases}
    for i, name in enumerate(GATES):
        y = top + i * row_h
        d.text((cols[0], y + 14), name, font=f, fill=INK)
        for col, rid in zip(cols[1:], ("R0001", "R0002", "R0003"), strict=True):
            gate = by_id[rid]["gates"][name]
            ok = gate["result"] == "PASS"
            d.text((col, y + 14), "pass" if ok else "FAIL", font=fb, fill=GREEN if ok else RED)
        d.line((40, y + row_h - 2, w - 40, y + row_h - 2), fill=RULE, width=1)
    img.save(OUT / "findings-release-gates.png", optimize=True)


def question_table(summary: dict[str, object]) -> None:
    # First pass through the seven sample questions (the ones asked against R0001
    # in demo step 3), not the later inspection / rollback repeats.
    questions = summary["questions"]
    assert isinstance(questions, list)
    first_seven = questions[:7]
    labels = [
        "Which, no rate",
        "Rate, no context",
        "Rate, region and accessory",
        "What the manual says",
        "Cross-page PDF row",
        "Empty graph result",
        "Ambiguous name",
    ]
    f, fb = font(SANS, 17), font(SANS_BOLD, 17)
    w, h = CANVAS
    img = Image.new("RGB", (w, h), WHITE)
    d = ImageDraw.Draw(img)
    title(
        d,
        "Sample questions against the active release",
        "Asked against R0001 in demo step 3. Source: results/sample-demo-output.txt",
        w,
    )
    cols = [40, 360, 700]
    top = 140
    row_h = 52
    for x, head in zip(cols, ["Case", "Status", "Release"], strict=True):
        d.text((x, top - 34), head, font=fb, fill=MUTED)
    d.line((40, top - 4, w - 40, top - 4), fill=RULE, width=2)
    for i, (label, item) in enumerate(zip(labels, first_seven, strict=True)):
        y = top + i * row_h
        status_full = str(item["status"])
        status, _, rel = status_full.partition(" (release ")
        rel = rel.rstrip(")")
        color = GREEN if status == "answered" else AMBER if status in {"needs_context", "ambiguous_name"} else INK
        if status == "no_extracted_assertion":
            color = BLUE
        d.text((cols[0], y + 14), label, font=f, fill=INK)
        d.text((cols[1], y + 14), status, font=fb, fill=color)
        d.text((cols[2], y + 14), rel, font=f, fill=INK)
        d.line((40, y + row_h - 2, w - 40, y + row_h - 2), fill=RULE, width=1)
    img.save(OUT / "findings-demo-questions.png", optimize=True)


def ingest_bars(summary: dict[str, object]) -> None:
    releases = summary["releases"]
    assert isinstance(releases, list)
    counts = releases[0]["counts"]
    bars = [
        ("Published use instructions", counts["instructions"], f"{counts['instructions']} published", GREEN),
        ("Passages in the index", counts["passages"], f"{counts['passages']} passages", BLUE),
        ("Rows held for review", counts["held_for_review"], f"{counts['held_for_review']} held", AMBER),
        ("Unsupported files (reported)", counts["unsupported"], f"{counts['unsupported']} file", AMBER),
    ]
    bar_chart(
        OUT / "findings-ingest.png",
        "What dataset v1 published, held and reported",
        "Source: results/sample-demo-output.txt, release R0001 counts.",
        [(label, v, text, color) for label, v, text, color in bars],
        "Held rows and the unsupported scan never reach answers. The name warning is kept as evidence.",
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
    terminal(test_summary_lines(elapsed_s), OUT / "test-summary.png", 88)
    terminal(release_terminal(), OUT / "ask-output.png", 110)
    gate_table(summary)
    question_table(summary)
    ingest_bars(summary)
    print("wrote", *sorted(p.name for p in OUT.glob("*.png")))


if __name__ == "__main__":
    main()
