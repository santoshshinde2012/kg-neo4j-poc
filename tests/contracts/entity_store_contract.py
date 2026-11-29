"""Behavior every entity graph store must share (in memory and Neo4j)."""

from __future__ import annotations

from dataclasses import replace
from typing import Protocol

from kg_poc.docint.graph.checker import OntologyChecker
from kg_poc.docint.graph.extractors.rules import RuleExtractor
from kg_poc.docint.graph.integrity import StoreIntegrity
from kg_poc.docint.graph.ontology import ONTOLOGY
from kg_poc.docint.graph.ports import GraphReader, GraphWriter
from kg_poc.docint.graph.refs import RegexReferenceLinker
from kg_poc.docint.graph.resolution.layers import LayeredResolver
from kg_poc.docint.graph.service import GraphService
from kg_poc.docint.ports import DocStore
from kg_poc.wiring.docint_graph import default_resolution_layers
from tests.contracts.docstore_contract import sample_build


class EntityStoreUnderTest(GraphReader, GraphWriter, Protocol):
    """A store that reads and writes the entity graph, as both implementations do."""


def check_entity_store_contract(store: EntityStoreUnderTest, docs: DocStore) -> None:
    docs.reset_all()
    store.reset_all()
    docs.ensure_schema()
    store.ensure_schema()
    docs.write(sample_build())
    service = GraphService(
        docs,
        store,
        store,
        extractor=RuleExtractor(),
        checker=OntologyChecker(ONTOLOGY),
        resolver=LayeredResolver(default_resolution_layers()),
        linker=RegexReferenceLinker(),
    )
    build = service.build()
    integrity = StoreIntegrity(docs, store, store)
    # the store holds exactly what was built, and loading it back gives the same graph
    assert store.counts() == build.counts()
    assert integrity.problems() == []
    loaded = store.load()
    assert {e.id: (e.name, e.aliases, e.merged_into) for e in loaded.entities} == {
        e.id: (e.name, e.aliases, e.merged_into) for e in build.entities
    }
    assert sorted(f.id for f in loaded.facts) == sorted(f.id for f in build.facts)
    assert sorted((r.chunk_id, r.section_id, r.text) for r in loaded.refs) == sorted(
        (r.chunk_id, r.section_id, r.text) for r in build.refs
    )
    assert loaded.unresolved == build.unresolved
    # building again replaces the graph and never duplicates
    service.build()
    assert store.counts() == build.counts()
    # a name or an alias finds the one canonical entity
    assert {e.id for e in store.find("A.B.C. Ltd")} >= {"organization:abc-ltd"}
    assert store.find("nothing like this anywhere") == []
    assert store.find("   ") == []
    # a person's answer is kept and survives a rebuild; undoing a merge keeps both entities
    pair = loaded.review[0]
    service.decide(pair.a_id, pair.b_id, "same")
    assert store.counts()["Review"] == 0
    service.undo(next(s.id for s in store.load().same_as if s.layer == 0))
    after = store.load()
    assert {e.id for e in after.entities} == {e.id for e in build.entities}
    assert all(not e.merged_into for e in after.entities if e.id in (pair.a_id, pair.b_id))
    service.build()
    assert store.counts()["Review"] == 0
    assert any(s.status == "undone" for s in store.load().same_as)
    # a removed chunk leaves orphans behind; the check finds them and prune removes them
    emptied = sample_build()
    docs.write(replace(emptied, documents=emptied.documents[:1], sections=(), chunks=(), artifacts=()))
    assert integrity.problems()
    assert integrity.prune() > 0
    assert integrity.problems() == []
    store.reset_all()
    assert store.counts()["Entity"] == 0
