"""Neo4j side of the ontology migration (see kg_poc.docint.graph.migration). Community edition only.

The backfill is one statement: CALL { ... } IN TRANSACTIONS commits every batch on its own, ON ERROR CONTINUE keeps
going past a failed batch, and REPORT STATUS says which rows committed. It MERGEs on the fact id before it deletes
the old relation, so a rerun, or a run cut short, never makes a second copy.
"""

from __future__ import annotations

from typing import Any, Final, LiteralString

from neo4j import Driver

from kg_poc.adapters.neo4j_entities import FACT_TYPES
from kg_poc.docint.graph.migration import (
    BackfillReport,
    Guard,
    Pointer,
    Shapes,
    location_chunks,
)
from kg_poc.docint.graph.ontology import LOCATED_IN, ONTOLOGY_V2

SCHEMA: Final[tuple[LiteralString, ...]] = (
    "CREATE CONSTRAINT ontology_pointer_id IF NOT EXISTS FOR (p:OntologyPointer) REQUIRE p.id IS UNIQUE",
    "CREATE INDEX located_in_id IF NOT EXISTS FOR ()-[r:LOCATED_IN]-() ON (r.id)",
)
_POINTER_ID: Final = "docint"
_READ_POINTER: Final[LiteralString] = "MATCH (p:OntologyPointer {id: $id}) RETURN properties(p) AS p"
_SAVE_POINTER: Final[LiteralString] = (
    "MERGE (p:OntologyPointer {id: $id}) SET p.version = $version, p.dual_read = $dual_read, p.retired = $retired"
)
_SHAPES: Final[LiteralString] = (
    "OPTIONAL MATCH (:Entity)-[r:RELATED_TO|LOCATED_IN]->(:Entity) "
    "RETURN count(CASE WHEN r:RELATED_TO AND r.related_kind = 'located_in' THEN 1 END) AS legacy, "
    "count(CASE WHEN r:LOCATED_IN THEN 1 END) AS new, "
    "count(CASE WHEN r:RELATED_TO AND r.related_kind <> 'located_in' THEN 1 END) AS other"
)
_SKIPPED: Final[LiteralString] = (
    "MATCH (a:Entity)-[old:RELATED_TO]->(b:Entity) WHERE old.related_kind = 'located_in' "
    "AND NOT (a.type IN $domain AND b.type IN $range) RETURN count(old) AS n"
)
_BACKFILL: Final[LiteralString] = (
    "MATCH (a:Entity)-[old:RELATED_TO]->(b:Entity) "
    "WHERE old.related_kind = 'located_in' AND a.type IN $domain AND b.type IN $range "
    "CALL (a, old, b) { "
    "MERGE (a)-[new:LOCATED_IN {id: old.id}]->(b) "
    "SET new += properties(old), new.ontology_version = $version, new.migrated_from = 'RELATED_TO' "
    "DELETE old "
    "} IN TRANSACTIONS OF $batch ROWS ON ERROR CONTINUE REPORT STATUS AS s "
    "RETURN s.transactionId AS tx, s.committed AS committed, s.errorMessage AS error"
)
_GUARD: Final[LiteralString] = (
    "OPTIONAL MATCH (:Entity)-[f]->(:Entity) WHERE type(f) IN $types "
    "RETURN count(f) AS facts, count(CASE WHEN coalesce(f.chunk_id, '') = '' OR coalesce(f.sentence, '') = '' "
    "OR NOT EXISTS { MATCH (c:Chunk) WHERE c.id = f.chunk_id } THEN 1 END) AS missing"
)
_LOCATIONS: Final[LiteralString] = (
    "MATCH (a:Entity)-[f:LOCATED_IN|RELATED_TO]->(b:Entity) "
    "WHERE f:LOCATED_IN OR ($dual_read AND f.related_kind = 'located_in') "
    "RETURN a.name AS a, b.name AS b, f.chunk_id AS chunk ORDER BY a, b, chunk"
)


class Neo4jOntologyMigration:
    """The migration steps against Neo4j."""

    def __init__(self, driver: Driver, database: str = "neo4j") -> None:
        """Create the Neo4j migration store."""
        self._driver = driver
        self._db = database

    def _run(self, query: LiteralString, **params: Any) -> list[dict[str, Any]]:
        """Run one query in a managed transaction and return its rows."""
        return [dict(r) for r in self._driver.execute_query(query, params, database_=self._db).records]

    def ensure_schema(self) -> None:
        """The pointer constraint and the index on LOCATED_IN ids."""
        for statement in SCHEMA:
            self._run(statement)

    def pointer(self) -> Pointer:
        """The saved pointer, or docint/1 with dual read when none was saved."""
        rows = self._run(_READ_POINTER, id=_POINTER_ID)
        if not rows:
            return Pointer()
        p = rows[0]["p"]
        return Pointer(p["version"], bool(p["dual_read"]), tuple(p.get("retired") or ()))

    def save_pointer(self, pointer: Pointer) -> None:
        """Save the pointer."""
        self._run(
            _SAVE_POINTER,
            id=_POINTER_ID,
            version=pointer.version,
            dual_read=pointer.dual_read,
            retired=list(pointer.retired),
        )

    def shapes(self) -> Shapes:
        """Count the location facts in each shape."""
        row = self._run(_SHAPES)[0]
        return Shapes(int(row["legacy"]), int(row["new"]), int(row["other"]))

    def backfill(self, batch_size: int) -> BackfillReport:
        """Replace every old-shape location fact with LOCATED_IN, a batch per transaction."""
        if batch_size < 1:
            raise ValueError("batch_size must be at least 1")
        ends = {"domain": list(LOCATED_IN.domain), "range": list(LOCATED_IN.range)}
        already = self.shapes().new
        skipped = int(self._run(_SKIPPED, **ends)[0]["n"])
        # CALL IN TRANSACTIONS needs an implicit (auto-commit) transaction, which a session provides
        with self._driver.session(database=self._db) as session:
            rows = [
                dict(r) for r in session.run(_BACKFILL, {**ends, "version": ONTOLOGY_V2.version, "batch": batch_size})
            ]
        committed = sum(bool(r["committed"]) for r in rows)
        errors = tuple(sorted({str(r["error"]) for r in rows if r["error"]}))
        batches = len({r["tx"] for r in rows})
        return BackfillReport(committed, already, skipped, len(rows) - committed, batches, errors)

    def guard(self) -> Guard:
        """Run the evidence guard over every fact type."""
        row = self._run(_GUARD, types=list(FACT_TYPES))[0]
        return Guard(int(row["facts"]), int(row["missing"]), location_chunks(self.locations(dual_read=True)))

    def locations(self, dual_read: bool) -> list[tuple[str, str, str]]:
        """(place, region, chunk id) for every location fact; the old shape only while dual read is on."""
        return [(r["a"], r["b"], r["chunk"]) for r in self._run(_LOCATIONS, dual_read=dual_read)]

    def reset_all(self) -> None:
        """Remove the pointer (the facts belong to the entity store)."""
        self._run("MATCH (p:OntologyPointer) DETACH DELETE p")
