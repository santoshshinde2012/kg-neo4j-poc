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
        "LBL-U@1:p1:s1",
        "Protective equipment. Wear gloves and eye protection.",
        EvidenceRef("LBL-U@1", "b" * 64, 1, "Protective equipment"),
        "section",
    )


def check_passage_contract(store: PassagesUnderTest) -> None:
    store.reset_all()
    store.ensure_schema()
    assert not store.has_release("R9001")
    store.write("R9001", [row_passage(), _other()])
    assert store.has_release("R9001")

    hits = store.search("R9001", "Crop B Pest C 0.5 L/ha Foliar spray", None, 5)
    assert hits, "expected at least one hit"
    assert hits[0].passage == row_passage()
    assert hits == sorted(hits, key=lambda h: (-h.score, h.passage.passage_id))

    # Document-version filter is applied inside the store, before results reach the caller.
    scoped = store.search("R9001", "gloves eye protection", ["LBL-T@1"], 5)
    assert all(h.passage.evidence.doc_version_id == "LBL-T@1" for h in scoped)
    assert store.search("R9001", "gloves eye protection", ["LBL-U@1"], 5)[0].passage == _other()
    assert store.search("R9001", "gloves", [], 5) == []

    # Release filter: another release never leaks in.
    assert store.search("R9002", "Crop B", None, 5) == []
    # Limit is honored; empty or stop-word-only queries return nothing instead of everything.
    assert len(store.search("R9001", "Crop B gloves", None, 1)) == 1
    assert store.search("R9001", "", None, 5) == []
    assert store.search("R9001", "the and of", None, 5) == []

    store.delete_release("R9001")
    assert not store.has_release("R9001")
    assert store.search("R9001", "Crop B", None, 5) == []
