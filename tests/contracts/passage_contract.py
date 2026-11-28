"""Behavior every passage store must share (keyword, embedding, file and Neo4j full-text)."""

from __future__ import annotations

from typing import Protocol

from kg_poc.domain.model import EvidenceRef, Passage
from kg_poc.ports import PassageRetriever, PassageWriter, Resettable
from tests.helpers import row_passage


class PassagesUnderTest(PassageWriter, PassageRetriever, Resettable, Protocol):
    pass


def _other() -> Passage:
    return Passage(
        "MAN-U@1:p1:s1",
        "Cleaning. Let the oven cool, then wipe the glass door with a damp cloth.",
        EvidenceRef("MAN-U@1", "b" * 64, 1, "Cleaning"),
        "section",
    )


def check_passage_contract(store: PassagesUnderTest) -> None:
    store.reset_all()
    store.ensure_schema()
    assert not store.has_release("R9001")
    store.write("R9001", [row_passage(), _other()])
    assert store.has_release("R9001")

    hits = store.search("R9001", "Chicken wings Convection 200 Wire rack", None, 5)
    assert hits, "expected at least one hit"
    assert hits[0].passage == row_passage()
    assert hits == sorted(hits, key=lambda h: (-h.score, h.passage.passage_id))

    # Document-version filter is applied inside the store, before results reach the caller.
    scoped = store.search("R9001", "damp cloth glass door", ["MAN-T@1"], 5)
    assert all(h.passage.evidence.doc_version_id == "MAN-T@1" for h in scoped)
    assert store.search("R9001", "damp cloth glass door", ["MAN-U@1"], 5)[0].passage == _other()
    assert store.search("R9001", "damp cloth", [], 5) == []

    # Release filter: another release never leaks in.
    assert store.search("R9002", "Chicken wings", None, 5) == []
    # Limit is honored; empty or stop-word-only queries return nothing instead of everything.
    assert len(store.search("R9001", "Chicken wings damp cloth", None, 1)) == 1
    assert store.search("R9001", "", None, 5) == []
    assert store.search("R9001", "the and of", None, 5) == []

    store.delete_release("R9001")
    assert not store.has_release("R9001")
    assert store.search("R9001", "Chicken wings", None, 5) == []
