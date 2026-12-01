"""Every golden question for documents against a real Neo4j, including the ones that count with Cypher."""

from __future__ import annotations

import pytest

from kg_poc.composition import App
from kg_poc.docint.corpus import entries_from_folder
from kg_poc.docint.qa import evaluation as qa_eval
from tests.helpers import ANALYST, ROOT

pytestmark = pytest.mark.integration


def test_all_golden_questions_pass_on_neo4j(neo4j_app: App) -> None:
    d = neo4j_app.docint
    d.store.ensure_schema()
    d.store.write(d.pipeline.build(entries_from_folder(ROOT / "data" / "docint" / "corpus")))
    d.search.indexer.index_all()
    d.graph.writer.ensure_schema()
    d.graph.service.build()
    d.graph.communities.refresh()
    results = qa_eval.run(d.ops.evaluator, qa_eval.load(ROOT / "data" / "docint" / "gold" / "answers.json"), ANALYST)
    failed = [(r.gold.question, r.problems) for r in results if not r.passed]
    assert not failed, failed
    assert len(results) >= 40
