"""A pass-through driver that records every ``execute_query`` call (statement, parameters, rows).

Used only by ``ask --trace`` to show the real Cypher a question ran. It changes nothing about the queries.
"""

from __future__ import annotations

from typing import Any

from neo4j import Driver

from kg_poc.domain.trace import QueryTrace, TracedQuery


class TracingDriver:
    """Wraps the Neo4j driver and records every query it runs, for `--trace`."""

    def __init__(self, driver: Driver, trace: QueryTrace) -> None:
        """Create the tracing driver."""
        self._driver = driver
        self._trace = trace

    def execute_query(self, query: str, *args: Any, **kwargs: Any) -> Any:
        """Run a query on the real driver and record it in the trace."""
        result = self._driver.execute_query(query, *args, **kwargs)
        parameters = {k: v for k, v in kwargs.items() if not k.endswith("_")}
        self._trace.add(TracedQuery(query, parameters, tuple(r.data() for r in result.records)))
        return result

    def __getattr__(self, name: str) -> Any:
        """Pass every other attribute through to the real driver."""
        return getattr(self._driver, name)
