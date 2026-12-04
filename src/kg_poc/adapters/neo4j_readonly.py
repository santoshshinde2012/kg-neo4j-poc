"""Runs a guarded query against Neo4j as a read: routed to a reader, with a time limit and a row limit."""

from __future__ import annotations

from collections.abc import Mapping
from types import TracebackType
from typing import Any

from neo4j import READ_ACCESS, Driver, Query, RoutingControl, Session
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


class ReadOnlyError(ValueError):
    """A write was asked of a process that only answers questions (KG_NEO4J_READ_ONLY)."""


class ReadOnlyDriver:
    """Wraps the Neo4j driver for the answering processes (``./run.sh ask`` and ``./run.sh api``).

    Every query runs in read access mode: ``execute_query`` is routed as a read and every session opens with read
    access, so Neo4j itself refuses a write ("Writing in read access mode not allowed"), also inside a subquery or a
    procedure. ``execute_write`` is refused here before it reaches the server. On Neo4j Community this is the least
    privilege there is: it has no roles, so the account could write through any other path.
    """

    def __init__(self, driver: Driver) -> None:
        """Wrap a driver."""
        self._driver = driver

    def execute_query(self, query: Any, *args: Any, **kwargs: Any) -> Any:
        """Run one query as a read."""
        kwargs["routing_"] = RoutingControl.READ
        return self._driver.execute_query(query, *args, **kwargs)

    def session(self, **config: Any) -> ReadOnlySession:
        """A session whose transactions are reads."""
        config["default_access_mode"] = READ_ACCESS
        return ReadOnlySession(self._driver.session(**config))

    def __getattr__(self, name: str) -> Any:
        """Pass every other attribute (close, verify_connectivity) through to the real driver."""
        return getattr(self._driver, name)


class ReadOnlySession:
    """A session in read access mode that refuses ``execute_write``."""

    def __init__(self, session: Session) -> None:
        """Wrap a session."""
        self._session = session

    def execute_write(self, *_args: Any, **_kwargs: Any) -> Any:
        """Refuse: this process answers questions and never writes."""
        raise ReadOnlyError("this process only answers questions and never writes to Neo4j (KG_NEO4J_READ_ONLY)")

    def __enter__(self) -> ReadOnlySession:
        """Use the session in a ``with`` block."""
        return self

    def __exit__(self, kind: type[BaseException] | None, exc: BaseException | None, tb: TracebackType | None) -> None:
        """Close the session."""
        self._session.close()

    def __getattr__(self, name: str) -> Any:
        """Pass ``run``, ``execute_read`` and the rest through to the real session (already in read access mode)."""
        return getattr(self._session, name)
