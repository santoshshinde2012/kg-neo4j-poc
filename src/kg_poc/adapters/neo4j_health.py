"""Readiness probe for the Neo4j backend: server, database, schema, and an active complete release."""

from __future__ import annotations

from typing import Any, Final, LiteralString

from neo4j import Driver
from neo4j.exceptions import Neo4jError

from kg_poc.adapters import neo4j_graph, neo4j_passages, neo4j_release
from kg_poc.domain.health import HealthItem
from kg_poc.ports import ReleaseReader

_SERVER: Final[LiteralString] = (
    "CALL dbms.components() YIELD name, versions, edition RETURN name, versions[0] AS v, edition"
)
_DATABASE: Final[LiteralString] = (
    "SHOW DATABASES YIELD name, currentStatus, access WHERE name = $db RETURN currentStatus AS status, access"
)
_INDEXES: Final[LiteralString] = "SHOW INDEXES YIELD name, state RETURN name, state"
_CONSTRAINTS: Final[LiteralString] = "SHOW CONSTRAINTS YIELD name RETURN count(name) AS n"
_ARTIFACTS: Final[LiteralString] = (
    "OPTIONAL MATCH (g:GraphArtifact {release_id: $rel}) WITH count(g) AS graph "
    "OPTIONAL MATCH (a:PassageArtifact {release_id: $rel}) RETURN graph, count(a) AS passages"
)
_EXPECTED_CONSTRAINTS: Final = sum(
    s.startswith("CREATE CONSTRAINT") for s in (*neo4j_graph.SCHEMA, *neo4j_passages.SCHEMA, *neo4j_release.SCHEMA)
)


class Neo4jHealthProbe:
    """Neo4j-backed health probe."""

    def __init__(self, driver: Driver, registry: ReleaseReader, database: str = "neo4j") -> None:
        """Create the Neo4j health probe."""
        self._driver = driver
        self._registry = registry
        self._db = database

    def _rows(self, query: LiteralString, **params: Any) -> list[dict[str, Any]]:
        """Run one read query and return its rows as dictionaries."""
        return [dict(r) for r in self._driver.execute_query(query, params, database_=self._db).records]

    def check(self) -> list[HealthItem]:
        """Run the checks and return one item per result."""
        items: list[HealthItem] = []
        try:
            server = self._rows(_SERVER)[0]
            items.append(HealthItem("server", True, f"{server['name']} {server['v']} {server['edition']}"))
            items.append(self._database())
            items.append(self._schema())
            items.append(self._release())
        except Neo4jError as exc:
            items.append(HealthItem("query", False, f"{exc.__class__.__name__}: {exc.message or exc}"))
        return items

    def _database(self) -> HealthItem:
        """Check that the database answers a trivial query."""
        rows = self._rows(_DATABASE, db=self._db)
        if not rows:
            return HealthItem("database", False, f"'{self._db}' does not exist")
        row = rows[0]
        return HealthItem("database", row["status"] == "online", f"{self._db} {row['status']} ({row['access']})")

    def _schema(self) -> HealthItem:
        """Check that the expected constraints and indexes exist."""
        constraints = int(self._rows(_CONSTRAINTS)[0]["n"])
        indexes = self._rows(_INDEXES)
        offline = sorted(str(i["name"]) for i in indexes if i["state"] != "ONLINE")
        has_text = any(i["name"] == "passage_text" for i in indexes)
        ok = constraints >= _EXPECTED_CONSTRAINTS and has_text and not offline
        detail = f"{constraints}/{_EXPECTED_CONSTRAINTS} constraints, {len(indexes)} indexes"
        if not has_text:
            detail += ", full-text index passage_text missing (run ./run.sh up)"
        if offline:
            detail += f", not online: {', '.join(offline)}"
        if constraints < _EXPECTED_CONSTRAINTS:
            detail += ", constraints missing (run ./run.sh up)"
        return HealthItem("schema", ok, detail)

    def _release(self) -> HealthItem:
        """Check that the active release has complete graph and passage artifacts."""
        active = self._registry.active()
        if active is None:
            return HealthItem("active-release", False, "none yet (run ./run.sh seed)")
        counts = self._rows(_ARTIFACTS, rel=active.manifest.release_id)[0]
        complete = counts["graph"] > 0 and counts["passages"] > 0
        detail = f"{active.manifest.release_id} ({active.manifest.dataset}), graph and passage artifacts "
        return HealthItem("active-release", complete, detail + ("complete" if complete else "incomplete"))
