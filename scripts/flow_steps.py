"""Write the step guides in docs/flow/<stage>/NN-<step>.md from the step content and the saved real outputs.

Every box of the architecture has its own page: why the step exists, a diagram, the input, the exact command, the real
output and the code and test that prove it. The pages are built from `flow_steps_content.py` (the words) and
`examples/flow/output/` (what the last real run printed), so a page cannot drift from either. The command of a capture
is read from `examples/flow/output/steps.tsv`, the file `scripts/capture_flow.sh` writes, so the command shown is the
command that ran.

    uv run python scripts/flow_steps.py            write every page
    uv run python scripts/flow_steps.py --check    report a page that is out of date and write nothing
"""

from __future__ import annotations

import shlex
import sys
from dataclasses import dataclass
from pathlib import Path

from flow_steps_content import COMMANDS, CONTENT, STAGE_FILES, Step
from visuals.flow_stage import SPECS, STEP_SLUGS, step_figure_name

ROOT = Path(__file__).resolve().parent.parent
FLOW = ROOT / "docs" / "flow"
OUTPUT = ROOT / "examples" / "flow" / "output"
PROBE = "uv run python scripts/flow_probe.py"
CYPHER = "docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < "
FIGURE_DESC = "Where the step sits in its stage: the boxes of the stage side by side, with this one lit."


@dataclass(frozen=True, slots=True)
class Page:
    """One step guide: where it lives, its place in the flow and its content."""

    stage: str
    number: int
    slug: str
    title: str
    step: Step

    @property
    def folder(self) -> str:
        return STAGE_FILES[self.stage]

    @property
    def filename(self) -> str:
        return f"{self.number:02d}-{self.slug}.md"

    @property
    def path(self) -> Path:
        return FLOW / self.folder / self.filename


def pages() -> list[Page]:
    """Every step guide in flow order."""
    out = []
    for stage, slugs in STEP_SLUGS.items():
        steps = CONTENT[stage]
        assert len(steps) == len(slugs) == len(SPECS[stage].steps), stage
        for i, (slug, step) in enumerate(zip(slugs, steps, strict=True)):
            out.append(Page(stage, i + 1, slug, SPECS[stage].steps[i].label, step))
    return out


def command_for(name: str) -> list[str]:
    """The command lines a capture ran, read from steps.tsv (a function-based capture has its own text in COMMANDS)."""
    if name in COMMANDS:
        return list(COMMANDS[name])
    for line in (OUTPUT / "steps.tsv").read_text(encoding="utf-8").splitlines():
        parts = line.split("\t")
        if parts[0] != name:
            continue
        args = parts[1:]
        if args[0] == "P":
            return [" ".join([PROBE, *(shlex.quote(a) for a in args[1:])])]
        if args[0] == "cypher":
            return [CYPHER + args[1]]
        if args[0] == "ask":
            return ["./run.sh docs ask " + shlex.quote(args[1])]
        return [" ".join(shlex.quote(a) for a in args)]
    raise KeyError(name)


def _fence(name: str) -> str:
    text = (OUTPUT / f"{name}.txt").read_text(encoding="utf-8").rstrip("\n")
    return f"<!-- output: {name} -->\n```text\n{text}\n```"


def _link(frm: Page, to: Page) -> str:
    rel = f"../{to.folder}/{to.filename}" if frm.folder != to.folder else to.filename
    return f"[{SPECS[to.stage].panel}: {to.title}]({rel})"


def render(page: Page, everything: list[Page]) -> str:
    """The markdown of one step guide."""
    s = page.step
    panel = SPECS[page.stage].panel
    stage_page = f"{page.folder}.md"
    count = len(STEP_SLUGS[page.stage])
    index = everything.index(page)
    part = list(STAGE_FILES).index(page.stage) + 1
    nav = [
        f"Step {page.number} of {count} in [{panel}](../{stage_page}), "
        f"part {part} of 7 in the [document flow](../README.md)."
    ]
    if index > 0:
        nav.append(f"Previous: {_link(page, everything[index - 1])}.")
    else:
        nav.append("Previous: [the document flow overview](../README.md).")
    if index + 1 < len(everything):
        nav.append(f"Next: {_link(page, everything[index + 1])}.")
    else:
        nav.append(
            "Next: [one PDF into a knowledge graph](../../one-pdf-journey.md), the same flow in thirteen stages."
        )
    figure = step_figure_name(page.stage, page.slug)
    alt = f"{FIGURE_DESC} The {panel} stage, step {page.number} of {count}: {page.title}."
    out = [
        f"# {panel}: {page.title}",
        "",
        " ".join(nav),
        "",
        '<p align="center">',
        "  <picture>",
        f'    <source media="(prefers-color-scheme: dark)" srcset="../../images/{figure}-dark.svg">',
        f'    <img src="../../images/{figure}-light.svg" alt="{alt}" width="760">',
        "  </picture>",
        "</p>",
        "",
        s.purpose,
        "",
        "Every output below was captured from a real run (`scripts/capture_flow.sh`), and a test checks that this page "
        "still matches the saved files.",
        "",
        "## Input",
        "",
    ]
    for sample, note in s.samples:
        out.append(f"- {sample.strip()}: {note}" if sample.startswith("(") else f"- `{sample}`: {note}")
    out.append("")
    for cap in s.inputs:
        out += [cap.caption, "", _fence(cap.name), ""]
    out += ["## Command", "", "```bash"]
    seen: list[str] = []
    for cap in [*s.inputs, *s.outputs]:
        for line in command_for(cap.name):
            if line not in seen:
                seen.append(line)
    out += [*seen, "```", "", "## Output", ""]
    for cap in s.outputs:
        out += [cap.caption, "", _fence(cap.name), ""]
    for png, caption in s.snapshots:
        out += [f"![{caption} (Neo4j Browser snapshot)](../../images/flow/{png})", ""]
    out += ["## What to notice", ""]
    out += [f"- {line}" for line in s.notice]
    out += ["", "## Limits", ""]
    out += [f"- {line}" for line in s.limits]
    out += ["", "## Proof", ""]
    out += [f"- Code: {', '.join(f'`{p}`' for p in s.code)}", f"- Test: {', '.join(f'`{p}`' for p in s.tests)}"]
    out += [
        "",
        f"Back to the stage guide: [{panel}](../{stage_page}). All steps: [the document flow](../README.md).",
        "",
    ]
    return "\n".join(out)


BEGIN, END = "<!-- steps:begin -->", "<!-- steps:end -->"


def stage_table(stage: str, everything: list[Page], prefix: str) -> str:
    """The table that links every step guide of one stage (prefix is the path from the page that shows it)."""
    rows = ["| Step | Guide | What it shows |", "|---|---|---|"]
    for page in (p for p in everything if p.stage == stage):
        what = page.step.purpose.split(". ")[0].rstrip(".") + "."
        rows.append(f"| {page.number} | [{page.title}]({prefix}{page.folder}/{page.filename}) | {what} |")
    return "\n".join(rows)


def with_block(text: str, block: str) -> str:
    """Replace the text between the step markers, which a hand-written page holds."""
    head, rest = text.split(BEGIN, 1)
    return head + BEGIN + "\n" + block + "\n" + END + rest.split(END, 1)[1]


def hand_written(everything: list[Page]) -> dict[Path, str]:
    """The stage pages and the flow index, with their step tables brought up to date."""
    out = {}
    for stage, folder in STAGE_FILES.items():
        path = FLOW / f"{folder}.md"
        text = path.read_text(encoding="utf-8")
        table = "Each box has its own guide, with a real input, the exact command, the real output and the proof:\n\n"
        out[path] = with_block(text, table + stage_table(stage, everything, ""))
    index = FLOW / "README.md"
    lists = []
    for stage in STAGE_FILES:
        lists += [f"### {SPECS[stage].panel}", "", stage_table(stage, everything, ""), ""]
    out[index] = with_block(index.read_text(encoding="utf-8"), "\n".join(lists).rstrip("\n"))
    return out


def main(argv: list[str]) -> int:
    check = "--check" in argv
    everything = pages()
    stale = []
    for path, fresh in hand_written(everything).items():
        if fresh != path.read_text(encoding="utf-8"):
            stale.append(str(path.relative_to(ROOT)))
            if not check:
                path.write_text(fresh, encoding="utf-8")
    for page in everything:
        fresh = render(page, everything)
        current = page.path.read_text(encoding="utf-8") if page.path.exists() else None
        if fresh != current:
            stale.append(str(page.path.relative_to(ROOT)))
            if not check:
                page.path.parent.mkdir(parents=True, exist_ok=True)
                page.path.write_text(fresh, encoding="utf-8")
    if stale and check:
        print("out of date: " + ", ".join(stale))
        return 1
    print(f"wrote {len(stale)} of {len(everything)} step guides" if stale else "the step guides are up to date")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
