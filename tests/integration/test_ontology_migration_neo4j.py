"""The ontology migration against a real Neo4j: the shared contract, a raw property copy, and the whole demo."""

from __future__ import annotations

from pathlib import Path

import pytest
from neo4j import Driver

from kg_poc.adapters.neo4j_docint import Neo4jDocStore
from kg_poc.adapters.neo4j_entities import Neo4jEntityStore
from kg_poc.adapters.neo4j_migration import Neo4jOntologyMigration
from kg_poc.composition import App
from kg_poc.migrate_demo import Demo
from tests.contracts.ontology_migration_contract import build_sample_graph, check_migration_contract

pytestmark = pytest.mark.integration

_RAW = (
    "MATCH (:Entity)-[r:RELATED_TO|LOCATED_IN]->(:Entity) WHERE r:LOCATED_IN OR r.related_kind = 'located_in' "
    "RETURN r.id AS id, type(r) AS type, properties(r) AS p ORDER BY id"
)


@pytest.fixture
def migration(driver: Driver) -> Neo4jOntologyMigration:
    store = Neo4jOntologyMigration(driver)
    store.reset_all()
    store.ensure_schema()
    return store


def test_neo4j_migration_meets_the_migration_contract(driver: Driver, migration: Neo4jOntologyMigration) -> None:
    check_migration_contract(migration, Neo4jEntityStore(driver), Neo4jDocStore(driver))


def test_the_backfill_copies_every_stored_property(driver: Driver, migration: Neo4jOntologyMigration) -> None:
    build_sample_graph(Neo4jEntityStore(driver), Neo4jDocStore(driver))
    before = {r["id"]: r for r in driver.execute_query(_RAW).records}
    assert {r["type"] for r in before.values()} == {"RELATED_TO"}
    migration.backfill(batch_size=1)
    after = {r["id"]: r for r in driver.execute_query(_RAW).records}
    assert after.keys() == before.keys()
    for rid, row in after.items():
        old, new = dict(before[rid]["p"]), dict(row["p"])
        assert row["type"] == "LOCATED_IN"
        assert new.pop("ontology_version") == "docint/2"
        assert new.pop("migrated_from") == "RELATED_TO"
        assert old.pop("ontology_version") == "docint/1"
        assert new == old, "every other property, the evidence included, is copied as it was"


def test_the_batch_size_must_be_positive(migration: Neo4jOntologyMigration) -> None:
    with pytest.raises(ValueError, match="at least 1"):
        migration.backfill(batch_size=0)


def test_the_whole_demo_passes_on_neo4j(neo4j_app: App, migration: Neo4jOntologyMigration, tmp_path: Path) -> None:
    lines: list[str] = []
    assert Demo(neo4j_app, migration, tmp_path, say=lines.append).run() == 0, "\n".join(lines)
    text = "\n".join(lines)
    assert "golden questions on docint/2: 44 of 44 as expected" in text
    assert "expected differences: none" in text
    assert "FAIL" not in text
    assert migration.pointer().retired == ("docint/1",)
