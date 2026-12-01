"""Leiden community detection against a real Neo4j with Graph Data Science (the compose ``neo4j-test`` service)."""

from __future__ import annotations

import pytest
from neo4j import Driver

from kg_poc.adapters.neo4j_leiden import GRAPH_NAME, Neo4jLeidenDetector
from kg_poc.composition import App
from tests.contracts.docstore_contract import sample_build

pytestmark = pytest.mark.integration

# Two tight triangles joined by one weak bridge.
EDGES: dict[tuple[str, str], float] = {
    ("a", "b"): 3.0,
    ("a", "c"): 3.0,
    ("b", "c"): 3.0,
    ("x", "y"): 3.0,
    ("x", "z"): 3.0,
    ("y", "z"): 3.0,
    ("c", "x"): 0.1,
}


@pytest.fixture
def detector(neo4j_app: App, driver: Driver) -> Neo4jLeidenDetector:
    del neo4j_app  # starts from an empty database
    driver.execute_query("UNWIND $ids AS i CREATE (:Entity {id: i})", ids=sorted({n for e in EDGES for n in e}))
    return Neo4jLeidenDetector(driver)


def test_the_installed_gds_supports_leiden(detector: Neo4jLeidenDetector) -> None:
    assert detector.version()[0].isdigit()


def test_leiden_separates_the_two_groups_and_is_repeatable(detector: Neo4jLeidenDetector) -> None:
    groups = detector.detect(EDGES)
    assert groups == [{"a", "b", "c"}, {"x", "y", "z"}]
    assert detector.detect(dict(reversed(list(EDGES.items())))) == groups


def test_the_projection_is_dropped_and_nothing_is_written(detector: Neo4jLeidenDetector, driver: Driver) -> None:
    detector.detect(EDGES)
    listed = driver.execute_query("CALL gds.graph.list() YIELD graphName RETURN graphName").records
    assert GRAPH_NAME not in [r["graphName"] for r in listed]
    props = driver.execute_query("MATCH (e:Entity) RETURN keys(e) AS k").records
    assert all(r["k"] == ["id"] for r in props)


def test_the_stored_graph_becomes_communities_through_the_app(neo4j_app: App) -> None:
    d = neo4j_app.docint
    d.store.ensure_schema()
    d.store.write(sample_build())
    d.graph.writer.ensure_schema()
    d.graph.service.build()
    found = d.graph.communities.refresh()
    assert found, "the sample graph has at least one community"
    again = d.graph.communities.refresh()
    assert [c.members for c in again] == [c.members for c in found], "same graph, same groups"
