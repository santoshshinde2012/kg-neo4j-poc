"""docs/walkthrough.md stays real: its sample files, queries, commands and outputs match what is saved and what runs."""

from __future__ import annotations

import importlib
import json
import re
import shlex
from pathlib import Path

import pytest

import localenv
import render_walkthrough_document as manual_pages
import sync_walkthrough
import walkthrough_trace as wt
from kg_poc.composition import App
from kg_poc.release.faults import StaleTemperatureFault
from tests.docs.test_docs_accuracy import FENCE

ROOT = Path(__file__).resolve().parents[2]

DOC = ROOT / "docs" / "walkthrough.md"
EXAMPLE = ROOT / "examples" / "walkthrough"
OUTPUT = EXAMPLE / "output"
V1 = EXAMPLE / "toaster-v1"
V2 = EXAMPLE / "toaster-v2"
CYPHER_PREFIX = "docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < "


def _doc() -> str:
    return DOC.read_text(encoding="utf-8")


def _steps() -> list[list[str]]:
    rows = [line.split("\t") for line in (OUTPUT / "steps.tsv").read_text(encoding="utf-8").splitlines()]
    return [row for row in rows if row]


def _documented_commands() -> list[str]:
    lines: list[str] = []
    for lang, body in FENCE.findall(_doc()):
        if lang == "bash":
            lines.extend(re.sub(r"\\\n\s*", " ", body).splitlines())
    return [line.strip() for line in lines if line.strip()]


def test_every_saved_output_is_shown_verbatim() -> None:
    doc = _doc()
    missing = [f.name for f in sorted(OUTPUT.glob("*.txt")) if f.read_text(encoding="utf-8").rstrip("\n") not in doc]
    assert not missing, f"re-run scripts/capture_walkthrough.sh and rebuild the page: {missing}"


def test_every_captured_step_is_a_command_shown_in_the_page() -> None:
    documented = _documented_commands()
    shown = {tuple(shlex.split(c)) for c in documented if c.startswith("./run.sh ")}
    missing: list[str] = []
    for name, *args in _steps():
        if args[0] == "./run.sh":
            if tuple(args) not in shown:
                missing.append(f"{name}: {shlex.join(args)}")
        elif args[0] == "cypher" and CYPHER_PREFIX + args[1] not in documented:
            missing.append(f"{name}: cypher {args[1]}")
    assert not missing, missing


def test_the_page_steps_and_the_saved_outputs_are_the_same_set() -> None:
    saved = {f.stem for f in OUTPUT.glob("*.txt")}
    assert saved == {name for name, *_ in _steps()}


def test_the_sample_files_and_queries_are_shown_verbatim() -> None:
    doc = _doc()
    files = [*sorted(V1.rglob("*")), *sorted((EXAMPLE / "queries").glob("*.cypher"))]
    files = [f for f in files if not f.name.startswith("view-")]  # a view query is named by its file, see below
    shown = [f for f in files if f.is_file()]
    assert shown, "no sample files"
    missing = [str(f.relative_to(ROOT)) for f in shown if f.read_text(encoding="utf-8").rstrip("\n") not in doc]
    assert not missing, missing
    for view in sorted((EXAMPLE / "queries").glob("view-*.cypher")):
        assert f"examples/walkthrough/queries/{view.name}" in doc or view.name == "view-demo-graph.cypher", view.name


def test_the_v2_manual_differs_from_v1_by_the_version_and_one_temperature() -> None:
    old = (V1 / "manuals" / "toaster-oven-100-manual-v1.md").read_text(encoding="utf-8").splitlines()
    new = (V2 / "manuals" / "toaster-oven-100-manual-v2.md").read_text(encoding="utf-8").splitlines()
    changed = [(a, b) for a, b in zip(old, new, strict=True) if a != b]
    assert len(changed) == 2
    assert "| Bagel | Toast | 180 | °C | 3 to 4 minutes | Wire rack | F1 |" in _doc()


def test_every_cypher_statement_is_release_scoped_and_read_only() -> None:
    for query in (EXAMPLE / "queries").glob("*.cypher"):
        text = query.read_text(encoding="utf-8")
        if (
            not query.name.startswith("show-") and query.stem != "view-schema"
        ):  # these describe the schema, not a release
            assert "release_id" in text, query.name
        assert not re.search(r"\b(CREATE|MERGE|DELETE|SET|REMOVE|DROP)\b", text), query.name


def test_the_numbers_in_the_page_match_the_saved_output() -> None:
    doc = _doc()
    counts = (OUTPUT / "08-cypher-counts.txt").read_text(encoding="utf-8")
    nodes = sum(int(n) for n in re.findall(r", (\d+)$", counts, re.M))
    rels = sum(int(n) for n in re.findall(r", (\d+)$", (OUTPUT / "10-cypher-relationships.txt").read_text(), re.M))
    assert "ten nodes and ten relationships" in doc
    assert (nodes, rels) == (10, 10)
    assert (
        "{'instructions': 2, 'passages': 7, 'held_for_review': 1, 'unsupported': 0}"
        in (OUTPUT / "05-seed.txt").read_text()
    )


def test_the_sample_publishes_gates_and_golden_questions_offline(memory_app: App) -> None:
    first = memory_app.releases.publish(V1)
    assert first.activated
    assert first.manifest.counts == {"instructions": 2, "passages": 7, "held_for_review": 1, "unsupported": 0}
    assert [r.name for r in first.validation.results if r.passed] == [r.name for r in first.validation.results]
    assert len(json.loads((V1 / "golden.json").read_text(encoding="utf-8"))) == 5


def test_the_stale_fault_fails_two_gates_and_the_good_v2_goes_live_then_rolls_back(memory_app: App) -> None:
    first = memory_app.releases.publish(V1)
    bad = memory_app.releases.publish(V2, [StaleTemperatureFault("TO-100", "200")])
    assert not bad.activated
    assert {r.name for r in bad.validation.results if not r.passed} == {"evidence-alignment", "golden-questions"}
    good = memory_app.releases.publish(V2)
    assert good.activated
    assert good.previous is not None
    memory_app.releases.rollback()
    active = memory_app.registry.active()
    assert active is not None
    assert active.manifest.release_id == first.manifest.release_id


@pytest.mark.parametrize(
    ("question", "status"),
    [
        ("Which appliances can cook Bagel in Toast mode?", "answered"),
        ("Which appliances can cook Waffle in Toast mode?", "no_extracted_assertion"),
        ("Which appliances can cook Frozen pizza in Bake mode?", "no_extracted_assertion"),
    ],
)
def test_the_questions_in_the_page_return_the_statuses_the_page_shows(
    memory_app: App, question: str, status: str
) -> None:
    from kg_poc.domain.questions import UseContext

    memory_app.releases.publish(V1)
    assert memory_app.answerer.answer(question, UseContext(None, None, None), None).status.value == status
    assert f"Status: {status}" in _doc()


def test_the_graph_figure_is_the_one_drawn_from_the_saved_query_result() -> None:
    doc = _doc()
    assert "images/sample-graph-light.svg" in doc
    assert "```mermaid" not in doc, "the walkthrough diagrams are code-made figures that tests compare with real output"


# --------------------------------------------------------------------------- outputs, trace and queries in the page

MARKED = re.compile(r"<!-- (output|trace|source): ([^>]+?) -->\n```(\w*)\n(.*?)\n```", re.DOTALL)
WALKTHROUGH_IMAGES = ROOT / "docs" / "images" / "walkthrough"
PNG_BUDGET = 260_000


def _marked(kind: str) -> list[tuple[str, str]]:
    return [(spec, body) for k, spec, _, body in MARKED.findall(_doc()) if k == kind]


def _squash(text: str) -> str:
    return " ".join(text.split())


def _trace_queries() -> dict[str, str]:
    text = (OUTPUT / "19-ask-trace.txt").read_text(encoding="utf-8")
    blocks = re.finditer(r"^\[(\d+)\]\n(.*?)(?:\n\n|\Z)", text, re.DOTALL | re.MULTILINE)
    return {m.group(1): m.group(2) for m in blocks}


def test_every_marked_output_in_the_page_is_the_saved_file_and_every_saved_file_is_marked() -> None:
    marked = dict(_marked("output"))
    for name, body in marked.items():
        saved = (OUTPUT / f"{name}.txt").read_text(encoding="utf-8").rstrip("\n")
        assert body == saved, f"{name}: run scripts/sync_walkthrough.py"
    assert {f.stem for f in OUTPUT.glob("*.txt")} == set(marked)


def test_every_marked_trace_excerpt_is_a_piece_of_the_saved_trace() -> None:
    queries = _trace_queries()
    assert len(queries) == 8, "the answered question runs eight Neo4j queries"
    for spec, body in _marked("trace"):
        number, _, mode = spec.partition(" ")
        lines = queries[number].splitlines()
        if mode == "summary":
            lines = [ln for ln in lines if ln.startswith(("parameters:", "rows:"))]
        assert body.splitlines() == lines, f"trace {spec}: run scripts/sync_walkthrough.py"
    assert "**eight** queries" in _doc()


def test_every_query_the_page_shows_from_the_code_is_the_one_the_code_runs() -> None:
    from_trace = {"_FIND_ENTITIES", "_FIND_GUIDANCE", "_SEARCH", "_ACTIVE"}
    recorded = _squash(" ".join(_trace_queries().values()))
    sources = _marked("source")
    assert {spec.split(":")[1] for spec, _ in sources} >= from_trace | {"_ACTIVATE"}
    for spec, body in sources:
        module, name = spec.split(":")
        statement = getattr(importlib.import_module(module), name)
        assert _squash(body) == _squash(statement), f"{spec} differs from the code"
        if name in from_trace:
            assert _squash(statement) in recorded, f"{spec} did not run in the saved trace"


def test_every_image_the_page_links_exists_and_every_walkthrough_image_is_linked() -> None:
    doc = _doc()
    linked = re.findall(r'(?:src|srcset)="(images/[^"]+)"', doc)
    assert linked
    for rel in linked:
        assert (ROOT / "docs" / rel).is_file(), rel
    used = {Path(rel).name for rel in linked if rel.startswith("images/walkthrough/")}
    overview = (ROOT / "docs" / "overview.md").read_text(encoding="utf-8")  # the demo graph is shown on the overview
    used |= {Path(rel).name for rel in re.findall(r'(?:src|srcset)="(images/walkthrough/[^"]+)"', overview)}
    used |= {Path(name).with_suffix(".png").name for name in used if name.endswith(".svg")}  # the PNG beside an SVG
    shipped = {p.name for p in WALKTHROUGH_IMAGES.iterdir() if p.suffix in {".png", ".svg"}}
    assert shipped == used, f"unused or missing: {sorted(shipped ^ used)}"


def test_screenshots_and_terminal_snapshots_say_they_are_single_theme_and_stay_small() -> None:
    doc = _doc()
    doc = " ".join(doc.split())
    assert "light theme" in doc, "the page must say the Browser pictures come in both themes"
    assert "dark theme" in doc
    assert "Terminal snapshots" in doc
    assert "single" in doc
    for svg in WALKTHROUGH_IMAGES.glob("*.svg"):
        assert svg.with_suffix(".png").is_file(), f"{svg.name} has no PNG beside it"
    for png in WALKTHROUGH_IMAGES.glob("*.png"):
        assert png.stat().st_size <= PNG_BUDGET, f"{png.name} is {png.stat().st_size} bytes; optimize it"


def test_the_page_has_the_sections_a_newcomer_needs() -> None:
    doc = _doc()
    for heading in (
        "## How to read this page",
        "## The document we follow",
        "## The idea in two minutes",
        "### 7.4 Follow one document end to end",
        "#### The passages of the document",
        "## Neo4j in five minutes",
        "### 7.2 The Neo4j queries behind one answer",
        "### 9.1 How the switch works inside Neo4j",
        "## 13. What this shows",
        "### 13.1 Advantages, and where you saw each one",
        "### 13.2 Limits, stated plainly",
        "### 13.3 When to use this approach, and when not to",
        "### 13.4 From proof of concept to production",
    ):
        assert heading in doc, heading


# --------------------------------------------------------------------------- one document, end to end


def test_every_generated_part_of_the_page_is_what_the_code_builds_from_the_saved_files() -> None:
    assert sync_walkthrough.render(_doc()) == _doc(), "run scripts/sync_walkthrough.py"
    for name in ("trace-table", "passages-table", "manual-numbered", "v2-diff"):
        assert f"<!-- generated: {name} -->" in _doc(), name


def test_the_trace_joins_the_file_the_graph_the_passage_and_the_answer_on_real_ids() -> None:
    t = wt.load()
    row, footnote = t.evidence_lines
    assert t.line(row).startswith("| Bagel | Toast | 200 | °C | 3 to 4 minutes | Wire rack | F1 |")
    assert t.line(footnote).startswith("F1: ")
    assert t.line(t.held.line).startswith("| Frozen pizza | Bake | 425 | °F |")
    fact = next(f for f in t.facts if f.instruction == t.answered_instruction)
    assert fact.passage == t.cited_passage
    assert (fact.temperature, fact.accessory) == ("200 °C", t.accessory)
    assert t.answered_instruction in t.graph_hits
    assert t.cited_passage in {p for p, _ in t.search_ranked}
    assert t.supported
    assert t.cited_quote == t.passage(t.cited_passage).text, "the citation quotes the stored passage"
    assert t.counts == {
        "instructions": len(t.facts),
        "passages": len(t.passages),
        "held_for_review": 1,
        "unsupported": 0,
    }
    assert [g.passed for g in t.gates] == [True] * 6


def test_every_passage_points_at_the_manual_lines_it_was_made_from() -> None:
    t = wt.load()
    for passage in t.passages:
        assert passage.lines, passage.passage_id
        text = " ".join(t.line(n) for n in passage.lines)
        if passage.kind == "table_row":
            cells = [c.strip() for c in t.line(passage.lines[0]).strip("|").split("|")]
            assert f"Food: {cells[0]};" in passage.text, passage.passage_id
            assert f"Temperature: {cells[2]};" in passage.text, passage.passage_id
        else:
            assert passage.section in text, passage.passage_id
    sections = {p.passage_id: p.lines for p in t.passages if p.kind == "section"}
    assert sections["MAN-100@1:p2:s1"][0] == 12, "the cooking guide section starts at its heading"


def test_the_manual_page_images_are_what_the_code_draws_from_the_manual_and_the_saved_run() -> None:
    t = wt.load()
    for name, annotated in (("doc-manual", False), ("doc-manual-evidence", True)):
        committed = (WALKTHROUGH_IMAGES / f"{name}.svg").read_text(encoding="utf-8")
        assert manual_pages.draw(t, annotated).svg() == committed, f"{name}: run scripts/render_walkthrough_document.py"
    notes = manual_pages._notes(t)
    assert {n for n, kind, *_ in notes if kind == "evidence"} == set(t.evidence_lines)
    assert t.held.line in {n for n, kind, *_ in notes if kind == "held"}


def test_the_v2_diff_is_the_two_changed_lines_and_nothing_else() -> None:
    diff = wt.manual_diff().splitlines()
    removed = [ln for ln in diff if ln.startswith("-") and not ln.startswith("---")]
    added = [ln for ln in diff if ln.startswith("+") and not ln.startswith("+++")]
    assert removed == [
        "-Document: MAN-100, version 1, region EU",
        "-| Bagel | Toast | 200 | °C | 3 to 4 minutes | Wire rack | F1 |",
    ]
    assert added == [
        "+Document: MAN-100, version 2, region EU",
        "+| Bagel | Toast | 180 | °C | 3 to 4 minutes | Wire rack | F1 |",
    ]


def test_helper_scripts_read_the_project_dotenv_so_a_clone_with_its_own_ports_stays_on_them(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text("# ports\nNEO4J_BOLT_PORT=27687\nNEO4J_HTTP_PORT='27474'\n", encoding="utf-8")
    assert localenv.dotenv("NEO4J_BOLT_PORT", env_file) == "27687"
    assert localenv.dotenv("NEO4J_HTTP_PORT", env_file) == "27474"
    assert localenv.dotenv("MISSING", env_file) is None
    assert localenv.dotenv("NEO4J_BOLT_PORT", tmp_path / "none") is None
    monkeypatch.setattr(localenv, "DOTENV", env_file)
    for name in ("NEO4J_URI", "NEO4J_BOLT_PORT", "NEO4J_HTTP_PORT"):
        monkeypatch.delenv(name, raising=False)
    assert localenv.env("NEO4J_HTTP_PORT", "17474") == "27474"
    assert localenv.bolt_uri() == "bolt://127.0.0.1:27687"
    monkeypatch.setenv("NEO4J_BOLT_PORT", "30000")
    assert localenv.bolt_uri() == "bolt://127.0.0.1:30000", "the environment wins over .env"
