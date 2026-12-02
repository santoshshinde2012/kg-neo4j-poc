"""Vectors are written to Neo4j in bounded batches, and a change of dimensions or quantization recreates the index."""

from __future__ import annotations

from typing import Any, cast

import pytest
from neo4j import Driver

from kg_poc.adapters import neo4j_search
from kg_poc.adapters.neo4j_search import STORE_BATCH, Neo4jChunkSearcher
from kg_poc.config import ConfigError
from kg_poc.docint.search.model import SearchFilter


class _Result:
    def __init__(self, records: list[dict[str, Any]]) -> None:
        self.records = records


class RecordingDriver:
    """Records every query; answers SHOW INDEXES with the configured dimensions."""

    def __init__(self, dimensions: int | None = None, quantization: str = "BINARY") -> None:
        self.calls: list[tuple[str, dict[str, Any]]] = []
        self.dimensions = dimensions
        self.quantization = quantization

    def execute_query(self, query: str, params: dict[str, Any], database_: str) -> _Result:  # noqa: ARG002
        self.calls.append((query, params))
        if query.startswith("SHOW INDEXES") and self.dimensions is not None:
            config = {
                "vector.dimensions": self.dimensions,
                "vector.quantization.type": self.quantization,
                "vector.default_search_expansion_factor": 3.0,
            }
            return _Result([{"options": {"indexConfig": config}}])
        return _Result([])


def _searcher(driver: RecordingDriver, quantization: str = "binary") -> Neo4jChunkSearcher:
    return Neo4jChunkSearcher(cast("Driver", driver), quantization=quantization)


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


def test_a_change_of_quantization_recreates_the_index_with_the_new_type() -> None:
    scalar = RecordingDriver(dimensions=256, quantization="SCALAR")
    _searcher(scalar, "binary").ensure_index(256)
    queries = [q for q, _ in scalar.calls]
    assert queries[1] == "DROP INDEX chunk_vec IF EXISTS"
    assert "`vector.quantization.type`: 'binary'" in queries[2]
    none = RecordingDriver()
    _searcher(none, "none").ensure_index(8)
    assert "`vector.quantization.type`: 'none'" in [q for q, _ in none.calls][1]


def test_an_unknown_quantization_is_refused() -> None:
    with pytest.raises(ConfigError, match="binary, scalar, none"):
        _searcher(RecordingDriver(), "int4")


def test_the_index_config_reports_quantization_and_expansion() -> None:
    assert _searcher(RecordingDriver()).index_config() == {"index": "none"}
    config = _searcher(RecordingDriver(dimensions=256)).index_config()
    assert config == {"index": "chunk_vec", "dimensions": "256", "quantization": "binary", "search expansion": "3.0"}


def test_the_exact_search_compares_every_vector_within_the_filter() -> None:
    driver = RecordingDriver()
    assert _searcher(driver).exact_vector_hits((1.0, 0.0), 3, SearchFilter(frozenset({"B@1", "A@1"}))) == []
    query, params = driver.calls[0]
    assert query == neo4j_search._EXACT
    assert "vector.similarity.cosine" in query
    assert params == {"vec": [1.0, 0.0], "docs": ["A@1", "B@1"], "limit": 3}
    _searcher(driver).exact_vector_hits((1.0, 0.0), 3, SearchFilter())
    assert driver.calls[1][1]["docs"] is None
