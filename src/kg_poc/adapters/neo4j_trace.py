"""A pass-through driver that records every ``execute_query`` call (statement, parameters, rows).

Used only by ``ask --trace`` to show the real Cypher a question ran. It changes nothing about the queries.
"""

from __future__ import annotations

from typing import Any

from neo4j import Driver

from kg_poc.domain.trace import QueryTrace, TracedQuery


class TracingDriver:
    def __init__(self, driver: Driver, trace: QueryTrace) -> None:
        self._driver = driver
        self._trace = trace

    def execute_query(self, query: str, *args: Any, **kwargs: Any) -> Any:
        result = self._driver.execute_query(query, *args, **kwargs)
        parameters = {k: v for k, v in kwargs.items() if not k.endswith("_")}
        self._trace.add(TracedQuery(query, parameters, tuple(r.data() for r in result.records)))
        return result

    def __getattr__(self, name: str) -> Any:
        return getattr(self._driver, name)
