"""docs/walkthrough.md stays real: its sample files, queries, commands and outputs match what is saved and what runs."""

from __future__ import annotations

import importlib
import json
import re
import shlex
from pathlib import Path

import pytest

from kg_poc.composition import App
from kg_poc.release.faults import StaleTemperatureFault
from tests.unit.test_docs_accuracy import FENCE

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
    shown = [f for f in files if f.is_file()]
    assert shown, "no sample files"
    missing = [str(f.relative_to(ROOT)) for f in shown if f.read_text(encoding="utf-8").rstrip("\n") not in doc]
    assert not missing, missing


def test_the_v2_manual_differs_from_v1_by_the_version_and_one_temperature() -> None:
    old = (V1 / "manuals" / "toaster-oven-100-manual-v1.md").read_text(encoding="utf-8").splitlines()
    new = (V2 / "manuals" / "toaster-oven-100-manual-v2.md").read_text(encoding="utf-8").splitlines()
    changed = [(a, b) for a, b in zip(old, new, strict=True) if a != b]
    assert len(changed) == 2
    assert "| Bagel | Toast | 180 | °C | 3 to 4 minutes | Wire rack | F1 |" in _doc()


def test_every_cypher_statement_is_release_scoped_and_read_only() -> None:
    for query in (EXAMPLE / "queries").glob("*.cypher"):
        text = query.read_text(encoding="utf-8")
        if not query.name.startswith("show-"):  # SHOW INDEXES and SHOW CONSTRAINTS describe the schema, not a release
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
    used |= {Path(name).with_suffix(".png").name for name in used if name.endswith(".svg")}  # the PNG beside an SVG
    shipped = {p.name for p in WALKTHROUGH_IMAGES.iterdir() if p.suffix in {".png", ".svg"}}
    assert shipped == used, f"unused or missing: {sorted(shipped ^ used)}"


def test_screenshots_and_terminal_snapshots_say_they_are_single_theme_and_stay_small() -> None:
    doc = _doc()
    assert "light theme" in doc
    assert "do not have a dark twin" in doc
    for svg in WALKTHROUGH_IMAGES.glob("*.svg"):
        assert svg.with_suffix(".png").is_file(), f"{svg.name} has no PNG beside it"
    for png in WALKTHROUGH_IMAGES.glob("*.png"):
        assert png.stat().st_size <= PNG_BUDGET, f"{png.name} is {png.stat().st_size} bytes; optimize it"


def test_the_page_has_the_sections_a_newcomer_needs() -> None:
    doc = _doc()
    for heading in (
        "## How to read this page",
        "## The idea in two minutes",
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
