"""Vectors are written to Neo4j in bounded batches, and a change of dimensions recreates the index."""

from __future__ import annotations

from typing import Any, cast

from neo4j import Driver

from kg_poc.adapters import neo4j_search
from kg_poc.adapters.neo4j_search import STORE_BATCH, Neo4jChunkSearcher


class _Result:
    def __init__(self, records: list[dict[str, Any]]) -> None:
        self.records = records


class RecordingDriver:
    """Records every query; answers SHOW INDEXES with the configured dimensions."""

    def __init__(self, dimensions: int | None = None) -> None:
        self.calls: list[tuple[str, dict[str, Any]]] = []
        self.dimensions = dimensions

    def execute_query(self, query: str, params: dict[str, Any], database_: str) -> _Result:  # noqa: ARG002
        self.calls.append((query, params))
        if query.startswith("SHOW INDEXES") and self.dimensions is not None:
            return _Result([{"options": {"indexConfig": {"vector.dimensions": self.dimensions}}}])
        return _Result([])


def _searcher(driver: RecordingDriver) -> Neo4jChunkSearcher:
    return Neo4jChunkSearcher(cast("Driver", driver))


def test_vectors_are_written_in_batches_and_every_vector_is_written_once() -> None:
    driver = RecordingDriver()
    total = STORE_BATCH * 2 + 7
    _searcher(driver).store({f"c{i}": (float(i), 1.0) for i in range(total)})
    batches = [p["rows"] for q, p in driver.calls if q == neo4j_search._STORE]
    assert [len(b) for b in batches] == [STORE_BATCH, STORE_BATCH, 7]
    assert sorted(r["id"] for b in batches for r in b) == sorted(f"c{i}" for i in range(total))


def test_no_vectors_means_no_write() -> None:
    driver = RecordingDriver()
    _searcher(driver).store({})
    assert driver.calls == []


def test_the_index_is_kept_when_the_dimensions_match_and_recreated_when_they_change() -> None:
    same = RecordingDriver(dimensions=256)
    _searcher(same).ensure_index(256)
    assert [q for q, _ in same.calls] == [neo4j_search._SHOW]
    changed = RecordingDriver(dimensions=256)
    _searcher(changed).ensure_index(384)
    queries = [q for q, _ in changed.calls]
    assert queries[1] == "DROP INDEX chunk_vec IF EXISTS"
    assert "`vector.dimensions`: 384" in queries[2]
    assert queries[3] == "CALL db.awaitIndexes(120)"
