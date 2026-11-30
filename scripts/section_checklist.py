"""Check that every section of every workflow document is complete, and print the checklist.

A section is a stage or a step of the workflow: a README stage, a flow stage guide, a flow step guide or a stage of the
one-PDF page (and the docs index). Each is checked for the same seven things:

    in/out   what goes in and what comes out
    command  the command that does it
    output   the real output of the command, copied from a captured run
    diagram  its diagram, in a light and a dark version that exist
    graph    a Neo4j Browser view (picture, query file, count) of what it inserts or reads, or the line "Not applicable"
    limits   what it does not do
    links    previous and next links that lead somewhere

    uv run python scripts/section_checklist.py          print the table (exit 1 when something is missing)
"""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

from flow_steps import pages as flow_pages
from flow_views import NOT_IN_THE_GRAPH, VIEWS
from visuals.flow_stage import SPECS, step_figure_name

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
ITEMS = ("in/out", "command", "output", "diagram", "graph", "limits", "links")
DONE, NA = "done", "n/a"
PICTURE = re.compile(r'<source media="\(prefers-color-scheme: dark\)" srcset="([^"]+)">\s*<img src="([^"]+)"')


@dataclass(slots=True)
class Section:
    """One section and, for each item, "done", "n/a" or the reason it is missing."""

    name: str
    status: dict[str, str] = field(default_factory=dict)

    @property
    def missing(self) -> dict[str, str]:
        return {k: v for k, v in self.status.items() if v not in (DONE, NA)}


def _exists(base: Path, rel: str) -> bool:
    return (base / rel).resolve().is_file()


def _pictures(body: str, base: Path) -> list[str]:
    """What is wrong with the light and dark pictures in a body: a pair that differs or a file that is missing."""
    problems = []
    for dark, light in PICTURE.findall(body):
        if dark.replace("-dark.", "-light.") != light:
            problems.append(f"{light} and {dark} are not a pair")
        for rel in (dark, light):
            if not _exists(base, rel):
                problems.append(f"{rel} does not exist")
    return problems


def _diagram(body: str, base: Path, figure: str) -> str:
    wanted = [f"{figure}-light.svg", f"{figure}-dark.svg"]
    for name in wanted:
        if not any(m.endswith(name) and _exists(base, m) for m in re.findall(r'(?:src|srcset)="([^"]+)"', body)):
            return f"no picture of {name}"
    return DONE


def _view_block(body: str, base: Path, query_dirs: tuple[str, ...]) -> str:
    """A picture in both themes, its query file and its count; or the line that says the section has no graph."""
    if "Not applicable:" in body:
        return NA
    pictures = PICTURE.findall(body)
    if not pictures:
        return "no picture of the graph"
    if problems := _pictures(body, base):
        return "; ".join(problems)
    queries = re.findall(r"examples/(?:flow|one-pdf)/queries/([\w-]+\.cypher)", body)
    if not queries or not all(any((ROOT / d / q).is_file() for d in query_dirs) for q in queries):
        return "no query file that exists"
    if not re.search(r"<!-- output: view-counts-[\w-]+ -->\n```text\nNodes drawn: \d+", body):
        return "no count of nodes and relationships"
    return DONE


def _links(head: str, anchors: set[str] | None, base: Path) -> str:
    for word in ("Previous", "Next"):
        m = re.search(rf"{word}: \[[^\]]+\]\(([^)]+)\)", head)
        if not m:
            return f"no {word} link"
        target = m[1]
        if target.startswith("#"):
            if anchors is not None and target[1:] not in anchors:
                return f"{word} link {target} leads nowhere"
        elif not (base / target.split("#")[0]).resolve().exists():
            return f"{word} link {target} leads nowhere"
    return DONE


def _slug(title: str) -> str:
    return re.sub(r"[^\w\- ]", "", title.lower()).replace(" ", "-")


def _anchors(text: str) -> set[str]:
    return {_slug(h) for h in re.findall(r"^#{1,6} (.+)$", text, re.M)}


def one_pdf() -> list[Section]:
    text = (DOCS / "one-pdf-journey.md").read_text(encoding="utf-8")
    anchors = _anchors(text)
    keys = ["input", "scan", "parse", "chunk", "embed", "extract", "resolve", "load", "present"]
    keys += ["retrieve", "answer", "evaluate", "lifecycle"]
    out = []
    for m in re.finditer(r"^## Stage (\d+): ([^\n]+)\n(.*?)(?=^## )", text, re.M | re.S):
        n, title, body = int(m[1]), m[2], m[3]
        head = body.split("\n\n", 1)[0]
        graph = body.split("### In the graph", 1)[1] if "### In the graph" in body else ""
        s = Section(f"one-pdf stage {n}: {title}")
        s.status["in/out"] = DONE if "**In:**" in head and "**Out:**" in head else "no In and Out line"
        s.status["command"] = DONE if "```bash" in body else "no command"
        s.status["output"] = DONE if "<!-- output: " in body else "no real output"
        s.status["diagram"] = _diagram(body, DOCS, f"images/one-pdf/one-pdf-{keys[n - 1]}")
        s.status["graph"] = _view_block(graph, DOCS, ("examples/one-pdf/queries",)) if graph else "no In the graph"
        s.status["limits"] = DONE if "**Limits.**" in body or "**Limits" in body else "no Limits"
        s.status["links"] = _links(head, anchors, DOCS)
        out.append(s)
    return out


def flow_stages() -> list[Section]:
    out = []
    for stage in SPECS:
        folder = {p.stage: p.folder for p in flow_pages()}[stage]
        path = DOCS / "flow" / f"{folder}.md"
        text = path.read_text(encoding="utf-8")
        head = text.split("\n\n", 2)[1]
        s = Section(f"flow stage guide: {SPECS[stage].panel}")
        s.status["in/out"] = DONE if "- **In:**" in text and "- **Out:**" in text else "no In and Out"
        s.status["command"] = DONE if "- **Command:**" in text and "```bash" in text else "no command"
        s.status["output"] = DONE if "<!-- output: " in text else "no real output"
        s.status["diagram"] = _diagram(text, path.parent, f"../images/{stage}")
        steps = [p for p in flow_pages() if p.stage == stage]
        blocks = text.split("**In the graph**")[1:]
        problems = []
        if "## In the graph" not in text or len(blocks) != len(steps):
            problems.append("a step lacks its graph block")
        for step, block in zip(steps, blocks, strict=False):
            kind = _view_block(block.split("**Proof**")[0], path.parent, ("examples/flow/queries",))
            expect = NA if (step.folder, step.slug) not in VIEWS else DONE
            if kind != expect:
                problems.append(f"step {step.number}: {kind}")
        s.status["graph"] = "; ".join(problems) or (NA if not any((p.folder, p.slug) in VIEWS for p in steps) else DONE)
        s.status["limits"] = DONE if re.search(r"^## Limits\n\n- ", text, re.M) else "no Limits"
        s.status["links"] = _links(head, None, path.parent)
        out.append(s)
    return out


def flow_steps() -> list[Section]:
    out = []
    everything = flow_pages()
    for page in everything:
        path = page.path
        text = path.read_text(encoding="utf-8")
        head = text.split("\n\n", 2)[1]
        s = Section(f"flow step guide: {SPECS[page.stage].panel}, step {page.number} {page.title}")
        s.status["in/out"] = DONE if "## Input" in text and "## Output" in text else "no Input and Output"
        s.status["command"] = DONE if re.search(r"## Command\n\n```bash\n\S", text) else "no command"
        s.status["output"] = DONE if re.search(r"<!-- output: [\w-]+ -->\n```text\n", text) else "no real output"
        s.status["diagram"] = _diagram(text, path.parent, f"../../images/{step_figure_name(page.stage, page.slug)}")
        graph = text.split("## In the graph", 1)[1].split("\n## ", 1)[0] if "## In the graph" in text else ""
        expect = DONE if (page.folder, page.slug) in VIEWS else NA
        got = _view_block(graph, path.parent, ("examples/flow/queries",)) if graph else "no In the graph"
        if expect == NA and (page.folder, page.slug) not in NOT_IN_THE_GRAPH:
            got = "neither a view nor a reason"
        s.status["graph"] = got if got == expect else f"expected {expect}, found {got}"
        s.status["limits"] = DONE if re.search(r"## Limits\n\n- \S", text) else "no Limits"
        s.status["links"] = _links(head, None, path.parent)
        out.append(s)
    return out


def readme() -> list[Section]:
    path = ROOT / "README.md"
    text = path.read_text(encoding="utf-8")
    anchors = _anchors(text)
    out = []
    for n, stage in enumerate(SPECS, 1):
        panel = SPECS[stage].panel
        m = re.search(rf"^### {n}\. {re.escape(panel)}\n(.*?)(?=^##)", text, re.M | re.S)
        body = m[1] if m else ""
        s = Section(f"README stage {n}: {panel}")
        s.status["in/out"] = DONE if "- **In:**" in body and "- **Out:**" in body else "no In and Out"
        s.status["command"] = DONE if "- **Command:**" in body else "no command"
        s.status["output"] = DONE if "- **Real input and output:** [" in body else "no link to the real output"
        s.status["diagram"] = _diagram(body, ROOT, f"docs/images/{stage}")
        line = re.search(r"- \*\*In Neo4j:\*\* (.+)", body)
        if not line:
            s.status["graph"] = "no In Neo4j line"
        elif "Not applicable:" in line[1]:
            s.status["graph"] = NA
        else:
            s.status["graph"] = _view_block(
                body + "<!-- output: view-counts-x -->\n```text\nNodes drawn: 1", ROOT, ("examples/flow/queries",)
            )
            if "counted from it" not in line[1]:
                s.status["graph"] = "no count"
        s.status["limits"] = DONE if "- **Limits:**" in body else "no Limits"
        s.status["links"] = _links(body, anchors, ROOT)
        out.append(s)
    return out


def docs_index() -> list[Section]:
    path = DOCS / "README.md"
    text = path.read_text(encoding="utf-8")
    s = Section("docs/README.md (the index)")
    s.status["in/out"] = NA
    s.status["command"] = NA
    s.status["output"] = NA
    s.status["diagram"] = _diagram(text, DOCS, "images/stage-map")
    graph = "images/one-pdf/one-pdf-whole-graph-light.png" in text and "(graph-views.md)" in text
    s.status["graph"] = DONE if graph and not _pictures(text, DOCS) else "no whole-graph picture and views link"
    s.status["limits"] = NA
    links = [f"flow/{folder}.md" for folder in ("01-business-sources", "02-intake", "03-content-extraction")]
    links += [
        f"flow/{f}.md" for f in ("04-understanding", "05-graph-building", "06-knowledge-stores", "07-use-and-operate")
    ]
    s.status["links"] = (
        DONE
        if all(f"({link})" in text for link in links) and "(flow/README.md)" in text
        else "a stage guide is not linked"
    )
    return [s]


def all_sections() -> list[Section]:
    return [*readme(), *docs_index(), *flow_stages(), *flow_steps(), *one_pdf()]


def table(sections: list[Section]) -> str:
    rows = ["| Section | " + " | ".join(ITEMS) + " |", "|---|" + "---|" * len(ITEMS)]
    rows += [f"| {s.name} | " + " | ".join(s.status.get(i, "MISSING") for i in ITEMS) + " |" for s in sections]
    return "\n".join(rows)


def main() -> int:
    sections = all_sections()
    print(table(sections))
    bad = [s for s in sections if s.missing]
    for s in bad:
        print(f"MISSING in {s.name}: {s.missing}", file=sys.stderr)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
