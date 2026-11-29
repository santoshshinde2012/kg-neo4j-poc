"""docs/walkthrough.md stays real: its sample files, queries, commands and outputs match what is saved and what runs."""

from __future__ import annotations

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


def test_the_mermaid_graph_draws_exactly_the_relationships_the_query_returned() -> None:
    drawn: dict[str, int] = {}
    for lang, body in FENCE.findall(_doc()):
        if lang == "mermaid" and "UseInstruction" in body:
            for rel in re.findall(r"-->\|([A-Z_]+)\|", body):
                drawn[rel] = drawn.get(rel, 0) + 1
    returned: dict[str, int] = {}
    for line in (OUTPUT / "10-cypher-relationships.txt").read_text(encoding="utf-8").splitlines()[1:]:
        _, rel, _, count = (part.strip().strip('"') for part in line.split(", "))
        returned[rel] = returned.get(rel, 0) + int(count)
    assert drawn == returned
