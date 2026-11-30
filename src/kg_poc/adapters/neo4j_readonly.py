"""Runs a guarded query against Neo4j as a read: routed to a reader, with a time limit and a row limit."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from neo4j import Driver, Query, RoutingControl
from neo4j.exceptions import Neo4jError

from kg_poc.docint.qa.ports import CypherError


class Neo4jReadOnlyRunner:
    """Neo4j-backed runner for guarded read-only queries, with a time limit and a row cap."""

    def __init__(self, driver: Driver, database: str = "neo4j") -> None:
        """Create the Neo4j read only runner."""
        self._driver = driver
        self._db = database

    def run(self, text: str, params: Mapping[str, Any], *, timeout_s: float, max_rows: int) -> list[dict[str, Any]]:
        """Run a read-only query with a time limit and a row cap, and return its rows."""
        try:
            result = self._driver.execute_query(
                Query(text, timeout=timeout_s),
                dict(params),
                routing_=RoutingControl.READ,
                database_=self._db,
            )
        except Neo4jError as exc:
            raise CypherError(exc.message or "the database refused the query") from exc
        return [dict(r) for r in result.records[:max_rows]]
