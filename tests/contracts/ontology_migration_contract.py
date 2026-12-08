"""Behavior every ontology migration store must share (in memory and Neo4j): idempotent, lossless, guarded."""

from __future__ import annotations

from dataclasses import replace

import pytest

from kg_poc.composition import build_app
from kg_poc.config import Settings
from kg_poc.docint.corpus import entries_from_folder
from kg_poc.docint.graph.checker import OntologyChecker
from kg_poc.docint.graph.extractors.rules import RuleExtractor
from kg_poc.docint.graph.migration import FROM_VERSION, TO_VERSION, MigrationStore, Pointer, is_legacy
from kg_poc.docint.graph.model import Fact
from kg_poc.docint.graph.ontology import ONTOLOGY
from kg_poc.docint.graph.refs import RegexReferenceLinker
from kg_poc.docint.graph.resolution.layers import LayeredResolver
from kg_poc.docint.ports import DocStore
from kg_poc.wiring.docint_graph import build_graph_service, default_resolution_layers
from tests.contracts.entity_store_contract import EntityStoreUnderTest
from tests.helpers import ROOT

CORPUS = ROOT / "data" / "docint" / "corpus"


def build_sample_graph(store: EntityStoreUnderTest, docs: DocStore) -> None:
    """The sample corpus and its entity graph under docint/1, in the stores under test."""
    docs.reset_all()
    store.reset_all()
    docs.ensure_schema()
    store.ensure_schema()
    pipeline = build_app(
        Settings(backend="memory", passage_store="memory-keyword", read_guard="direct")
    ).docint.pipeline
    docs.write(pipeline.build(entries_from_folder(CORPUS)))
    build_graph_service(
        docs,
        store,
        store,
        extractor=RuleExtractor(),
        checker=OntologyChecker(ONTOLOGY),
        resolver=LayeredResolver(default_resolution_layers()),
        linker=RegexReferenceLinker(),
    ).build()


def _evidence(f: Fact) -> tuple[object, ...]:
    """Every field of a fact except the two the migration is meant to change."""
    return (f.id, f.source_id, f.target_id, f.related_kind, f.confidence, f.sentence, f.chunk_id, f.doc_id, f.run_id)


def check_migration_contract(migration: MigrationStore, store: EntityStoreUnderTest, docs: DocStore) -> None:
    build_sample_graph(store, docs)
    # the pointer starts at docint/1 with dual read, and saves what it is given
    assert migration.pointer() == Pointer(FROM_VERSION, dual_read=True, retired=())
    migration.save_pointer(Pointer(TO_VERSION, dual_read=False, retired=(FROM_VERSION,)))
    assert migration.pointer() == Pointer(TO_VERSION, dual_read=False, retired=(FROM_VERSION,))
    migration.save_pointer(Pointer())

    before = store.load()
    legacy = {f.id: f for f in before.facts if is_legacy(f)}
    assert len(legacy) == 2
    assert all(f.ontology_version == FROM_VERSION for f in before.facts), "every fact carries its ontology version"
    shapes = migration.shapes()
    assert (shapes.legacy, shapes.new, shapes.other_related) == (2, 0, 1)
    assert len(migration.locations(dual_read=True)) == 2
    assert migration.locations(dual_read=False) == []
    guard_before = migration.guard()
    assert guard_before.ok
    assert guard_before.facts == len(before.facts)

    # the backfill replaces the old shape and keeps every piece of evidence
    report = migration.backfill(batch_size=1)
    assert (report.migrated, report.already, report.skipped, report.failed) == (2, 0, 0, 0)
    assert report.batches == 2
    after = store.load()
    moved = {f.id: f for f in after.facts if f.type == "LOCATED_IN"}
    assert moved.keys() == legacy.keys()
    for fid, f in moved.items():
        assert _evidence(f) == _evidence(legacy[fid])
        assert f.ontology_version == TO_VERSION
    assert not any(is_legacy(f) for f in after.facts)
    assert len(after.facts) == len(before.facts)
    assert sorted(f.id for f in after.facts) == sorted(f.id for f in before.facts)
    assert migration.locations(dual_read=False) == migration.locations(dual_read=True)

    # a rerun changes nothing
    counts = store.counts()
    again = migration.backfill(batch_size=1)
    assert (again.migrated, again.already, again.failed) == (0, 2, 0)
    assert store.counts() == counts
    assert {f.id: _evidence(f) for f in store.load().facts} == {f.id: _evidence(f) for f in after.facts}

    # the evidence guard: nothing went missing, and the location facts cite the same chunks
    guard_after = migration.guard()
    assert guard_after.ok
    assert guard_after.facts == guard_before.facts
    assert guard_after.location_chunks == guard_before.location_chunks

    # an old-shape fact that LOCATED_IN cannot hold is skipped, and a fact without its evidence is caught
    loaded = store.load()
    org = next(e for e in loaded.entities if e.label == "Organization" and not e.merged_into)
    place = next(e for e in loaded.entities if e.label == "Location")
    template = next(iter(legacy.values()))
    odd = replace(template, id="odd", source_id=org.id, target_id=place.id, ontology_version=FROM_VERSION)
    bare = replace(template, id="bare", type="LOCATED_IN", related_kind="", chunk_id="", sentence="")
    store.write(replace(loaded, facts=(*loaded.facts, odd, bare)))
    with pytest.raises(ValueError, match="at least 1"):
        migration.backfill(batch_size=0)
    skipped = migration.backfill(batch_size=10)
    assert (skipped.migrated, skipped.skipped) == (0, 1)
    assert migration.shapes().legacy == 1
    assert migration.guard().missing_evidence == 1
