"""End to end on Neo4j: the article's flow, release protocol, parity with the in-memory adapters, and the CLI."""

from __future__ import annotations

import os
import subprocess
import sys

import pytest

from kg_poc.composition import App
from kg_poc.domain.answers import Answer, AnswerStatus
from kg_poc.domain.questions import ApplicationContext
from kg_poc.release.checks import load_golden
from kg_poc.release.faults import DropPassagesFault, StaleRateFault
from tests.helpers import ROOT, V1, V2

pytestmark = pytest.mark.integration

RATE_Q = "Which products are labeled for Crop B against Pest C, and at what rate?"
M1_FOLIAR = ApplicationContext(market="M1", method="Foliar spray")
EXTRA = [
    (RATE_Q, ApplicationContext(market="M1", method="Soil drench")),
    (RATE_Q, ApplicationContext(market="M2")),
    ("Which products are labeled for Crop E against Pest C, and at what rate?", ApplicationContext("M1")),
    ("Which products are labeled for Crop E against Pest F?", ApplicationContext()),
    ("Which products are labeled for Crop Q against Pest C?", ApplicationContext()),
    ("What does the Product D 10 WG label say about water?", ApplicationContext()),
    ("What does the Product K 5 EC label say about Pest Z?", ApplicationContext()),
]


def _shape(a: Answer) -> tuple[object, ...]:
    """Everything that matters in an answer, independent of store-specific scores."""
    return (
        a.status,
        tuple(
            (f.instruction.assertion_id, f.instruction.rate_text, f.citation.passage_id if f.citation else None)
            for f in a.findings
        ),
        tuple(f.instruction.assertion_id for f in a.withheld),
        tuple(sorted(c.passage_id for c in a.citations)),
        a.missing_context,
        a.candidates,
    )


def test_neo4j_answers_match_in_memory_answers(neo4j_app: App, memory_app: App) -> None:
    neo4j_app.releases.publish(V1)
    memory_app.releases.publish(V1)
    questions = [(c.question, c.context) for c in load_golden(V1 / "golden.json")] + EXTRA
    for question, ctx in questions:
        assert _shape(neo4j_app.answerer.answer(question, ctx)) == _shape(memory_app.answerer.answer(question, ctx)), (
            question,
            ctx,
        )


def test_article_flow_and_release_protocol_on_neo4j(neo4j_app: App) -> None:
    first = neo4j_app.releases.publish(V1)
    assert first.activated, first.validation
    assert all(r.passed for r in first.validation.results)

    a = neo4j_app.answerer.answer(RATE_Q, M1_FOLIAR)
    assert a.status is AnswerStatus.ANSWERED
    assert {f.instruction.product_id: f.instruction.rate_text for f in a.findings} == {"P-A": "0.5", "P-D": "0.2"}
    assert all(f.citation and f.citation.evidence.doc_version_id.startswith(("LBL-A@2", "LBL-D@1")) for f in a.findings)
    assert neo4j_app.answerer.answer(RATE_Q, ApplicationContext()).status is AnswerStatus.NEEDS_CONTEXT

    bad = neo4j_app.releases.publish(V2, [StaleRateFault("P-A", "0.5")])
    assert not bad.activated
    assert {r.name for r in bad.validation.results if not r.passed} == {"evidence-alignment", "golden-questions"}
    assert neo4j_app.answerer.answer(RATE_Q, M1_FOLIAR).release_id == "R0001"

    dropped = neo4j_app.releases.build_candidate(V2, [DropPassagesFault("LBL-A")])
    assert "retrieval-visibility" in {r.name for r in dropped.validation.results if not r.passed}

    good = neo4j_app.releases.publish(V2)
    assert good.activated
    assert good.previous == "R0001"
    now = neo4j_app.answerer.answer(RATE_Q, M1_FOLIAR)
    assert (now.release_id, now.findings[0].instruction.rate_text) == ("R0004", "0.6")
    pinned = neo4j_app.answerer.answer(RATE_Q, M1_FOLIAR, "R0001")
    assert pinned.findings[0].instruction.rate_text == "0.5", "a pinned request keeps its release"

    assert neo4j_app.releases.rollback() == ("R0001", "R0004")
    assert neo4j_app.answerer.answer(RATE_Q, M1_FOLIAR).findings[0].instruction.rate_text == "0.5"
    neo4j_app.releases.discard("R0002")
    statuses = {r.manifest.release_id: r.status.value for r in neo4j_app.registry.list_releases()}
    assert statuses == {"R0001": "active", "R0002": "discarded", "R0003": "failed", "R0004": "retired"}
    actions = [e.action for e in neo4j_app.registry.history()]
    assert actions.count("activated") == 3


def test_graph_in_neo4j_with_a_separate_file_passage_store(file_store_app: App) -> None:
    result = file_store_app.releases.publish(V1)
    assert result.activated, result.validation
    a = file_store_app.answerer.answer(RATE_Q, M1_FOLIAR)
    assert a.status is AnswerStatus.ANSWERED
    assert result.manifest.passage_artifact == "file-vector:R0001"


def test_cli_demo_against_neo4j(neo4j_app: App) -> None:
    env = {**os.environ, "NEO4J_URI": neo4j_app.settings.neo4j_uri, "NEO4J_PASSWORD": neo4j_app.settings.neo4j_password}
    proc = subprocess.run(
        [sys.executable, "-m", "kg_poc.cli", "demo"],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=300,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert "active release is still R0001" in proc.stdout
    assert "Status: no_extracted_assertion" in proc.stdout
    assert proc.stderr == "", "no driver warnings or deprecations"
