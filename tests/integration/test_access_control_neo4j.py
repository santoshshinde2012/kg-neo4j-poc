"""Access control against a real server: counts, lists, searches and summaries stay inside the readable documents."""

from __future__ import annotations

import json
from collections.abc import Iterator

import pytest

from kg_poc.composition import App
from kg_poc.docint.access import Requester
from kg_poc.docint.qa.model import DocAnswer
from tests.contracts.docstore_contract import sample_build
from tests.helpers import ANALYST

pytestmark = pytest.mark.integration

INTERN = Requester.of("ivan", ["interns"])
LEGAL = Requester.of("lena", ["legal"])


@pytest.fixture
def corpus(neo4j_app: App) -> Iterator[App]:
    d = neo4j_app.docint
    d.store.ensure_schema()
    d.store.write(sample_build())
    d.search.indexer.index_all()
    d.graph.writer.ensure_schema()
    d.graph.service.build()
    d.graph.communities.refresh()
    yield neo4j_app
    neo4j_app.reset()


def _ask(app: App, question: str, who: Requester | None) -> DocAnswer:
    return app.docint.qa.answerer.ask(question, requester=who)


def _docs(answer: DocAnswer) -> set[str]:
    return {i.doc_id for i in answer.evidence if i.doc_id}


def test_a_count_over_the_graph_counts_only_what_the_requester_may_read(corpus: App) -> None:
    question = "How many of each type are there?"
    everyone = _ask(corpus, question, ANALYST)
    legal = _ask(corpus, question, LEGAL)
    intern = _ask(corpus, question, INTERN)
    counted = {
        a: next(i.text for i in x.evidence if i.kind == "count") for a, x in (("all", everyone), ("legal", legal))
    }
    assert counted["all"] != counted["legal"], "documents of other groups must not be in the count"
    assert not any(i.kind == "count" for i in intern.evidence) or "Contract" not in next(
        i.text for i in intern.evidence if i.kind == "count"
    )


def test_a_list_over_the_graph_names_only_entities_a_readable_document_mentions(corpus: App) -> None:
    question = "List all vendors"
    everyone = next(i.text for i in _ask(corpus, question, ANALYST).evidence if i.kind == "count")
    intern = _ask(corpus, question, INTERN)
    shown = " ".join(i.text for i in intern.evidence)
    names = [n.strip().split(" (")[0] for n in everyone.split(": ", 1)[1].split("; ")]
    assert names
    hidden = [n for n in names if n not in shown]
    assert hidden, "the intern must not see vendors that only restricted documents mention"
    assert _docs(intern) <= {"PROCUREMENT-POLICY@1", "PROCUREMENT-POLICY@2"}


def test_a_party_question_never_returns_a_contract_of_a_document_the_requester_cannot_read(corpus: App) -> None:
    question = "How many contracts is Acme Corp party to?"
    assert _docs(_ask(corpus, question, ANALYST)) >= {"ACME-SUPPLY@1"}
    assert not (_docs(_ask(corpus, question, INTERN)) - {"PROCUREMENT-POLICY@1", "PROCUREMENT-POLICY@2"})
    assert "ACME-SUPPLY@1" not in _docs(_ask(corpus, question, Requester.of("rita", ["risk"])))


def test_vector_and_keyword_search_in_the_database_are_limited_to_readable_documents(corpus: App) -> None:
    search = corpus.docint.search.service
    scope = corpus.docint.access.scope(INTERN)
    for mode in ("keyword", "vector", "hybrid", "rerank"):
        hits = search.search("notice period days", mode=mode, limit=20, scope=scope)
        assert {h.chunk.doc_id for h in hits} <= scope.allowed, mode
        assert not search.search("notice period days", mode=mode, limit=20, scope=corpus.docint.access.scope(None)), (
            mode
        )


def test_summaries_and_walks_stay_inside_the_readable_documents_and_denials_leave_ids_only(corpus: App) -> None:
    big = _ask(corpus, "Give me the big picture across all contracts", INTERN)
    assert not {"Acme", "Globex", "ABC"} & set(big.text.replace(",", " ").split())
    linked = _ask(
        corpus, "Who is party to the Acme supply agreement and who supplies Orion?", Requester.of("rita", ["risk"])
    )
    assert _docs(linked) <= corpus.docint.access.scope(Requester.of("rita", ["risk"])).allowed
    events = corpus.docint.ops.auditor.events("access_denied")
    assert events
    blob = json.dumps([dict(e.detail) for e in events])
    for secret in ("45 days", "Globex Services", "13.50", "Widget"):
        assert secret not in blob
