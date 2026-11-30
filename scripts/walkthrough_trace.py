"""Follow one document through the walkthrough, using only what the real runs saved.

The sample manual, the Cypher results saved by `scripts/capture_walkthrough.sh` (passages and fact trace), the `seed`
report, the `ask --json` answer and the `ask --trace` queries all say something about the same document. This module
reads them and joins them on their real identifiers: the passage ids, the use instruction id, the release id and the
line numbers of the manual file. Three things are built from it, and a test compares each with the page:

- the traceability figure (`document-trace` in scripts/visuals/walkthrough_figures.py),
- the manual page images (scripts/render_walkthrough_document.py),
- the generated tables and blocks in docs/walkthrough.md (scripts/sync_walkthrough.py).

Nothing here is typed in by hand. If a saved file changes, so does everything drawn from it.
"""

from __future__ import annotations

import csv
import difflib
import json
import re
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXAMPLE = ROOT / "examples" / "walkthrough"
OUTPUT = EXAMPLE / "output"
V1_MANUAL = EXAMPLE / "toaster-v1" / "manuals" / "toaster-oven-100-manual-v1.md"
V2_MANUAL = EXAMPLE / "toaster-v2" / "manuals" / "toaster-oven-100-manual-v2.md"

_PAGE = re.compile(r"^<!-- page (\d+) -->$")
_HEADING = re.compile(r"^#{1,6} ")
_FOOTNOTE = re.compile(r"^(F\d+):")


@dataclass(frozen=True, slots=True)
class Passage:
    passage_id: str
    kind: str
    page: int
    section: str
    row: int | None
    text: str
    lines: tuple[int, ...]  # 1-based line numbers of the manual file this passage was made from


@dataclass(frozen=True, slots=True)
class Fact:
    row: int
    instruction: str
    passage: str
    appliance: str
    food: str
    mode: str
    manual: str
    temperature: str
    accessory: str


@dataclass(frozen=True, slots=True)
class Held:
    passage: str
    row: int
    line: int
    label: str
    reason: str


@dataclass(frozen=True, slots=True)
class Gate:
    name: str
    passed: bool
    detail: str


@dataclass(frozen=True, slots=True)
class Trace:
    manual_file: str
    manual_lines: tuple[str, ...]
    document: str  # MAN-100@1
    sha256: str  # first twelve hex digits, as `seed` prints them
    release_id: str
    counts: dict[str, int]
    passages: tuple[Passage, ...]
    facts: tuple[Fact, ...]
    held: Held
    gates: tuple[Gate, ...]
    question: str
    region: str
    accessory: str
    answered_instruction: str
    cited_passage: str
    cited_quote: str
    answer_line: str
    supported: bool
    evidence_lines: tuple[int, ...]  # the lines of the manual the answer rests on
    context_lines: tuple[int, ...]  # the section heading and table header that give those lines their meaning
    graph_hits: tuple[str, ...]  # instruction ids returned by the graph query
    search_ranked: tuple[tuple[str, float], ...]  # passage ids with full-text scores, best first

    def line(self, number: int) -> str:
        return self.manual_lines[number - 1]

    def passage(self, passage_id: str) -> Passage:
        return next(p for p in self.passages if p.passage_id == passage_id)


# ---------------------------------------------------------------------------------------------- reading saved files


def read_output(name: str) -> str:
    return (OUTPUT / f"{name}.txt").read_text(encoding="utf-8").rstrip("\n")


def cypher_table(name: str) -> list[dict[str, str | None]]:
    """The saved cypher-shell `--format plain` result as dicts. NULL becomes None; numbers stay text."""
    lines = read_output(name).splitlines()
    header = next(csv.reader([lines[0]], skipinitialspace=True))
    rows = csv.reader(lines[1:], skipinitialspace=True)
    return [{k: (None if v == "NULL" else v) for k, v in zip(header, row, strict=True)} for row in rows]


def _trace_rows(number: int) -> list[dict[str, object]]:
    text = read_output("19-ask-trace")
    block = re.search(rf"^\[{number}\]\n(.*?)(?:\n\n|\Z)", text, re.DOTALL | re.MULTILINE)
    if block is None:
        raise ValueError(f"query {number} is not in the saved trace")
    return [json.loads(ln) for ln in block.group(1).splitlines() if ln.startswith("  {")]


# ---------------------------------------------------------------------------------------------- the manual file


def read_manual(path: Path = V1_MANUAL) -> tuple[str, ...]:
    return tuple(path.read_text(encoding="utf-8").splitlines())


def _sections(lines: tuple[str, ...]) -> dict[tuple[int, int], tuple[int, int]]:
    """(page, section number) -> first and last line of that section, the way the reader numbers them."""
    out: dict[tuple[int, int], tuple[int, int]] = {}
    page, count, start = 1, 0, 0
    last = 0

    def close() -> None:
        if start:
            out[(page, count)] = (start, last)

    for number, text in enumerate(lines, 1):
        marker = _PAGE.match(text)
        if marker:
            close()
            page, count, start = int(marker.group(1)), 0, 0
        elif _HEADING.match(text):
            close()
            count, start = count + 1, number
            last = number
        elif text.strip() and start:
            last = number
    close()
    return out


def _table_rows(lines: tuple[str, ...], page: int) -> list[int]:
    """Line numbers of the data rows of the table on a page, in order."""
    on_page, rows, in_table = 0, [], False
    for number, text in enumerate(lines, 1):
        marker = _PAGE.match(text)
        if marker:
            on_page = int(marker.group(1))
        if on_page != page:
            continue
        if text.startswith("|"):
            if set(text.replace("|", "").strip()) <= {"-", ":", " "}:
                in_table = True
            elif in_table:
                rows.append(number)
        else:
            in_table = False
    return rows


def _footnote_lines(lines: tuple[str, ...]) -> dict[str, int]:
    found = {}
    for number, text in enumerate(lines, 1):
        marker = _FOOTNOTE.match(text)
        if marker:
            found[marker.group(1)] = number
    return found


def _row_notes(text: str) -> list[str]:
    cells = [c.strip() for c in text.strip().strip("|").split("|")]
    return re.findall(r"F\d+", cells[-1]) if cells else []


def passage_lines(lines: tuple[str, ...], passage_id: str, kind: str, page: int, row: int | None) -> tuple[int, ...]:
    """The manual lines one passage came from. `MAN-100@1:p2:s1` is section 1 of page 2, `...:t1:r1` is row 1."""
    if kind == "table_row":
        assert row is not None
        line = _table_rows(lines, page)[row - 1]
        notes = _footnote_lines(lines)
        return (line, *[notes[n] for n in _row_notes(lines[line - 1]) if n in notes])
    number = int(passage_id.rsplit(":s", 1)[1])
    first, last = _sections(lines)[(page, number)]
    return tuple(range(first, last + 1))


# ---------------------------------------------------------------------------------------------- the whole trace


def _gates(seed: str) -> tuple[Gate, ...]:
    found = re.findall(r"^\s+\[(PASS|FAIL)\] (\S+)\s+(.*)$", seed, re.MULTILINE)
    return tuple(Gate(name, status == "PASS", detail.strip()) for status, name, detail in found)


def _context(step: str) -> tuple[str, str]:
    for line in (OUTPUT / "steps.tsv").read_text(encoding="utf-8").splitlines():
        name, *args = line.split("\t")
        if name == step:
            return args[args.index("--region") + 1], args[args.index("--accessory") + 1]
    raise ValueError(f"{step} is not in steps.tsv")


def _seed_report(seed: str) -> tuple[str, str, str, str]:
    """(release id, document id, sha256, counts text) from the saved seed report."""
    release = re.search(r"^release (R\d{4})", seed, re.MULTILINE)
    sha = re.search(r"^\s+documents\s+(\S+) sha256:([0-9a-f]+)", seed, re.MULTILINE)
    counts = re.search(r"counts\s+(\{.*\})", seed)
    if not (release and sha and counts):
        raise ValueError("05-seed.txt does not look like a seed report")
    return release.group(1), sha.group(1), sha.group(2), counts.group(1)


def _load_passages(lines: tuple[str, ...]) -> tuple[Passage, ...]:
    """The passages saved by the Cypher run, each with the manual lines it was made from."""
    out = []
    for r in cypher_table("09a-cypher-passages"):
        row = int(r["row"]) if r["row"] else None
        page = int(r["page"] or 0)
        out.append(
            Passage(
                r["passage"] or "",
                r["kind"] or "",
                page,
                r["section"] or "",
                row,
                r["text"] or "",
                passage_lines(lines, r["passage"] or "", r["kind"] or "", page, row),
            )
        )
    return tuple(out)


def _load_facts() -> tuple[Fact, ...]:
    """The fact trace saved by the Cypher run."""
    return tuple(
        Fact(
            int(r["row"] or 0),
            r["instruction"] or "",
            r["passage"] or "",
            r["appliance"] or "",
            r["food"] or "",
            r["mode"] or "",
            r["manual"] or "",
            r["temperature"] or "",
            r["accessory"] or "",
        )
        for r in cypher_table("09b-cypher-fact-trace")
    )


def _load_held(lines: tuple[str, ...]) -> Held:
    """The one row the ingest report held back for review."""
    held_line = re.search(
        r"^\s+- (\S+) p\.(\d+) \(([^,]+), row (\d+)\) \[([^\]]+)\]: (.+)$",
        read_output("04-ingest-report"),
        re.MULTILINE,
    )
    if held_line is None:
        raise ValueError("04-ingest-report.txt shows no held row")
    held_row = int(held_line.group(4))
    held_id = f"{held_line.group(1)}:p{held_line.group(2)}:t1:r{held_row}"
    return Held(
        held_id,
        held_row,
        _table_rows(lines, int(held_line.group(2)))[held_row - 1],
        held_line.group(5),
        held_line.group(6),
    )


def _is_separator(line: str) -> bool:
    """A Markdown table separator row, such as `|---|:--:|`."""
    return line.startswith("|") and set(line.replace("|", "").strip()) <= {"-", ":", " "}


def _table_header_line(lines: tuple[str, ...], first_row: int) -> int:
    """The line number of the header row of the table that holds ``first_row``."""
    return next(
        n
        for n in range(first_row, 0, -1)
        if lines[n - 1].startswith("|") and not _is_separator(lines[n - 1]) and _is_separator(lines[n])
    )


def _section_heading_line(lines: tuple[str, ...], passages: tuple[Passage, ...], cited: Passage) -> int:
    """The line number of the heading of the section that holds the cited passage."""
    section = next(p for p in passages if p.section == cited.section and p.kind == "section")
    number = int(section.passage_id.rsplit(":s", 1)[1])
    return _sections(lines)[(cited.page, number)][0]


def load() -> Trace:
    """Read every saved output and the manual, and tie them into one trace."""
    lines = read_manual()
    release_id, document, sha256, counts = _seed_report(read_output("05-seed"))
    passages = _load_passages(lines)
    answer = json.loads(read_output("18-ask-json"))
    finding = answer["findings"][0]
    cited = finding["citation"]["passage_id"]
    cited_passage = next(p for p in passages if p.passage_id == cited)
    region, accessory = _context("17-ask-answered")
    answer_text = read_output("17-ask-answered")
    answer_line = next(ln.strip()[2:] for ln in answer_text.splitlines() if ln.startswith("  - "))
    q6 = _trace_rows(6)
    q7 = _trace_rows(7)
    return Trace(
        manual_file=str(V1_MANUAL.relative_to(ROOT)),
        manual_lines=lines,
        document=document,
        sha256=sha256,
        release_id=release_id,
        counts={k: int(v) for k, v in re.findall(r"'(\w+)': (\d+)", counts)},
        passages=passages,
        facts=_load_facts(),
        held=_load_held(lines),
        gates=_gates(read_output("05-seed")),
        question=answer["question"],
        region=region,
        accessory=accessory,
        answered_instruction=finding["instruction"]["assertion_id"],
        cited_passage=cited,
        cited_quote=finding["citation"]["quote"],
        answer_line=answer_line,
        supported=bool(finding["support"]["supported"]),
        evidence_lines=cited_passage.lines,
        context_lines=(
            _section_heading_line(lines, passages, cited_passage),
            _table_header_line(lines, cited_passage.lines[0]),
        ),
        graph_hits=tuple(str(r["u"]["assertion_id"]) for r in q6),  # type: ignore[index]
        search_ranked=tuple((str(r["p"]["passage_id"]), float(r["score"])) for r in q7),  # type: ignore[index, arg-type]
    )


# ---------------------------------------------------------------------------------------------- generated text


def _cell(text: str) -> str:
    return text.replace("|", "\\|")


def numbered_manual(t: Trace) -> str:
    """The manual file with its line numbers, as a text block for the page."""
    width = len(str(len(t.manual_lines)))
    body = "\n".join(f"{n:>{width}}  {text}".rstrip() for n, text in enumerate(t.manual_lines, 1))
    return f"```text\n{body}\n```"


def manual_diff() -> str:
    """The real difference between the version 1 and version 2 manual files."""
    old, new = read_manual(V1_MANUAL), read_manual(V2_MANUAL)
    diff = difflib.unified_diff(
        old, new, fromfile=str(V1_MANUAL.relative_to(ROOT)), tofile=str(V2_MANUAL.relative_to(ROOT)), lineterm="", n=1
    )
    return "```diff\n" + "\n".join(diff) + "\n```"


def lines_label(numbers: tuple[int, ...]) -> str:
    return "line " + ", ".join(map(str, numbers)) if len(numbers) == 1 else "lines " + ", ".join(map(str, numbers))


def _span(numbers: tuple[int, ...]) -> str:
    """Lines as a short range when they are consecutive, such as `8-9`, otherwise a list."""
    if len(numbers) > 1 and list(numbers) == list(range(numbers[0], numbers[-1] + 1)):
        return f"lines {numbers[0]}-{numbers[-1]}"
    return lines_label(numbers)


def passages_block(t: Trace) -> str:
    """Every passage of the document: its id, the manual lines it came from, and its full text."""
    out = ["| Passage id | Made from | Text, exactly as stored |", "|---|---|---|"]
    for p in t.passages:
        out.append(f"| `{p.passage_id}` | {_span(p.lines)} | {_cell(p.text)} |")
    return "\n".join(out)


def trace_table(t: Trace) -> str:
    cited = t.passage(t.cited_passage)
    fact = next(f for f in t.facts if f.instruction == t.answered_instruction)
    other = next(f for f in t.facts if f.instruction != t.answered_instruction)
    ranked = [p for p, _ in t.search_ranked]
    rank, score = ranked.index(t.cited_passage) + 1, dict(t.search_ranked)[t.cited_passage]
    pages = sum(1 for ln in t.manual_lines if _PAGE.match(ln))
    gates = ", ".join(f"{g.name} {'pass' if g.passed else 'FAIL'}" for g in t.gates)
    held = t.held
    counts = t.counts
    where = f"page {cited.page}, section {cited.section}, row {cited.row}"
    rows = [
        (
            "The document",
            f"`{t.document}`, sha256 `{t.sha256}`, {len(t.manual_lines)} lines on {pages} pages",
            f"`{t.manual_file}`",
        ),
        (
            "Its passages",
            f"{len(t.passages)} passages. Row {cited.row} became `{cited.passage_id}`, made from {_span(cited.lines)} "
            "(the row and its footnote)",
            "[the passage table below](#the-passages-of-the-document)",
        ),
        (
            "Rows read",
            f"{len(t.facts) + 1} table rows. {len(t.facts)} passed. Row {held.row} "
            f"(`{held.passage}`, line {held.line}) was held: {_cell(held.reason)}",
            "step 4, `ingest-report`",
        ),
        (
            "Graph nodes",
            f"`{fact.instruction}` (a use instruction) with `{fact.appliance}`, `{fact.food}`, `{fact.mode}` and "
            f"`{fact.manual}`. Row {other.row} became `{other.instruction}` ({other.accessory})",
            "[the fact trace](#74-follow-one-document-end-to-end)",
        ),
        (
            "Graph relationships",
            f"`{fact.instruction}` FOR_APPLIANCE `{fact.appliance}`, FOR_FOOD `{fact.food}`, IN_MODE `{fact.mode}`, "
            f"STATED_IN `{fact.manual}`; and `{fact.appliance}` HAS_MANUAL `{fact.manual}`",
            "step 6.3",
        ),
        (
            "The release",
            f"`{t.release_id}`, with {counts['instructions']} instructions, {counts['passages']} passages and "
            f"{counts['held_for_review']} held row",
            "step 5, `seed`",
        ),
        ("The gates", gates, "step 5, `seed`"),
        ("A question", f'"{t.question}" with region {t.region} and accessory {t.accessory}', "step 7, `ask`"),
        (
            "Graph hits",
            f"The Cypher lookup for `{fact.food}` in `{fact.mode}` returned {len(t.graph_hits)} instructions: "
            + " and ".join(f"`{h}`" for h in t.graph_hits)
            + f". The accessory `{t.accessory}` leaves `{t.answered_instruction}`",
            "query 6 in step 7.2",
        ),
        (
            "Passage hit",
            f"The instruction names `{t.cited_passage}`. The full-text search also returned it, rank {rank} of "
            f"{len(t.search_ranked)}, score {score:.3f}",
            "query 7 in step 7.2",
        ),
        (
            "Evidence check",
            "The passage states the same temperature, unit and accessory as the instruction: "
            f"supported = {str(t.supported).lower()}",
            "step 7.1",
        ),
        ("The cited answer", f"`{t.answer_line}`", "step 7"),
        (
            "Back to the document",
            f"The citation points to {where}: {_span(t.evidence_lines)} of `{t.manual_file}`",
            "[the highlighted page](#74-follow-one-document-end-to-end)",
        ),
    ]
    out = ["| # | Stage | What exists, with its real identifiers | Where you saw it |", "|---|---|---|---|"]
    out += [f"| {n} | **{stage}** | {what} | {src} |" for n, (stage, what, src) in enumerate(rows, 1)]
    return "\n".join(out)
