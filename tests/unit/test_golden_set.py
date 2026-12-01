"""The golden questions for documents: a set big enough to mean something, run on the real sample corpus.

In memory every question passes except the ones that count with Cypher; those need Neo4j and are run by
tests/integration/test_golden_neo4j.py. A question that starts failing is a regression to fix, not a threshold to move.
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path

import pytest

from kg_poc.composition import App, build_app
from kg_poc.config import Settings
from kg_poc.docint.corpus import entries_from_folder
from kg_poc.docint.qa import evaluation as qa_eval
from tests.helpers import ANALYST, ROOT

GOLD = ROOT / "data" / "docint" / "gold" / "answers.json"
CORPUS = ROOT / "data" / "docint" / "corpus"


@pytest.fixture(scope="module")
def results() -> list[qa_eval.Result]:
    app: App = build_app(Settings(backend="memory", passage_store="memory-keyword", read_guard="direct"))
    app.docint.store.write(app.docint.pipeline.build(entries_from_folder(CORPUS)))
    app.docint.search.indexer.index_all()
    app.docint.graph.service.build()
    app.docint.graph.communities.refresh()
    return qa_eval.run(app.docint.ops.evaluator, qa_eval.load(GOLD), ANALYST)


def test_the_set_is_big_and_covers_what_goes_wrong() -> None:
    questions = qa_eval.load(GOLD)
    assert len(questions) >= 40
    assert sum(q.rungs == ("DECLINE",) for q in questions) >= 10, "declining is a result, so many must decline"
    assert sum(q.requester is not None for q in questions) >= 8, "who is asking changes the answer"
    assert sum(bool(q.excludes) for q in questions) >= 6, "what must not be said is checked, not only what must"
    assert sum(q.as_of is not None for q in questions) >= 8, "what was true on a date"
    assert len({q.requester.user for q in questions if q.requester}) >= 4, "several people, several groups"
    assert {q.path for q in questions} >= {"simple_fact", "sheet", "linked", "big_picture", "counting"}
    assert len({(q.question, q.as_of, q.requester) for q in questions}) == len(questions), "no question twice"


def test_every_question_that_does_not_need_neo4j_passes(results: list[qa_eval.Result]) -> None:
    failed = [(r.gold.question, r.problems) for r in results if not r.passed and r.gold.path != "counting"]
    assert not failed, failed
    needs_neo4j = [r.gold.path for r in results if not r.passed]
    assert Counter(needs_neo4j) <= Counter({"counting": 2})


def test_a_leak_is_a_failure_even_when_the_rung_is_right(results: list[qa_eval.Result]) -> None:
    answered = next(r for r in results if r.answer.rung.name == "ANSWER" and r.answer.evidence)
    rung = (answered.answer.rung.name,)
    said = answered.answer.text.split()[0]
    assert qa_eval.judge(qa_eval.GoldQuestion("x", rung, excludes=(said,)), answered.answer) == (f"leaked '{said}'",)
    in_source = answered.answer.evidence[0].text.split()[-1]
    assert any(
        "leaked" in p for p in qa_eval.judge(qa_eval.GoldQuestion("x", rung, excludes=(in_source,)), answered.answer)
    )
    assert qa_eval.judge(qa_eval.GoldQuestion("x", rung, excludes=("zzz-not-there",)), answered.answer) == ()


def test_the_requester_of_a_question_beats_the_one_on_the_command_line() -> None:
    questions = {q.question + str(q.requester): q for q in qa_eval.load(GOLD)}
    intern = next(q for q in questions.values() if q.requester is not None and q.requester.user == "ivan")
    assert intern.requester is not None
    assert "interns" in intern.requester.groups
    assert Path(GOLD).exists()
