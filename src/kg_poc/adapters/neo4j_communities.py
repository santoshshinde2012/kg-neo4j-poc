"""Neo4j communities: a Community node per group, with an IN_COMMUNITY relationship from each member entity."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, Final, LiteralString

from neo4j import Driver

from kg_poc.docint.graph.communities.model import Community

SCHEMA: Final[LiteralString] = "CREATE CONSTRAINT community_id IF NOT EXISTS FOR (n:Community) REQUIRE n.id IS UNIQUE"
_CLEAR: Final[LiteralString] = "MATCH (c:Community) CALL (c) { DETACH DELETE c } IN TRANSACTIONS OF 1000 ROWS"
_WRITE: Final[LiteralString] = (
    "UNWIND $rows AS r MERGE (c:Community {id: r.id}) "
    "SET c.title = r.title, c.summary = r.summary, c.size = r.size, c.doc_ids = r.doc_ids, c.built_at = r.built_at "
    "WITH c, r UNWIND r.members AS m MATCH (e:Entity {id: m}) MERGE (e)-[:IN_COMMUNITY]->(c)"
)
_LOAD: Final[LiteralString] = (
    "MATCH (c:Community) OPTIONAL MATCH (e:Entity)-[:IN_COMMUNITY]->(c) "
    "RETURN c.id AS id, c.title AS title, c.summary AS summary, c.doc_ids AS doc_ids, c.built_at AS built_at, "
    "collect(e.id) AS members ORDER BY c.id"
)


class Neo4jCommunityStore:
    """Neo4j-backed community store."""

    def __init__(self, driver: Driver, database: str = "neo4j") -> None:
        """Create the Neo4j community store."""
        self._driver = driver
        self._db = database

    def _run(self, query: LiteralString, **params: Any) -> list[dict[str, Any]]:
        """Run one read query and return its rows as dictionaries."""
        return [dict(r) for r in self._driver.execute_query(query, params, database_=self._db).records]

    def _implicit(self, query: LiteralString) -> None:
        """Batched deletes (CALL IN TRANSACTIONS) need an implicit transaction, which a session provides."""
        with self._driver.session(database=self._db) as session:
            session.run(query).consume()

    def ensure_schema(self) -> None:
        """Nothing to create in memory."""
        self._run(SCHEMA)

    def replace(self, communities: Sequence[Community]) -> None:
        """Store these communities and no others, with a link from each member entity."""
        self._implicit(_CLEAR)
        if communities:
            rows = [
                {
                    "id": c.id,
                    "title": c.title,
                    "summary": c.summary,
                    "size": c.size,
                    "doc_ids": list(c.doc_ids),
                    "built_at": c.built_at,
                    "members": list(c.members),
                }
                for c in communities
            ]
            self._run(_WRITE, rows=rows)

    def load(self) -> list[Community]:
        """Load the stored data back into memory."""
        return [
            Community(
                r["id"],
                r["title"],
                r["summary"],
                tuple(sorted(r["members"])),
                tuple(r["doc_ids"] or ()),
                r["built_at"] or "",
            )
            for r in self._run(_LOAD)
        ]

    def reset_all(self) -> None:
        """Delete everything this store holds, so the next run starts clean."""
        self._implicit(_CLEAR)
