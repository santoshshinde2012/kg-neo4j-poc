"""Neo4j graph store: schema, release-scoped writes and the narrow, parameterized serving queries.

Every statement is a constant string. Values travel only as parameters; node labels and relationship types come
from the ontology contract and are written into the constants, never assembled from input data.
"""

from __future__ import annotations

from typing import Any, Final, LiteralString

from neo4j import Driver, ManagedTransaction

from kg_poc.domain.model import (
    Appliance,
    Entity,
    EntityKind,
    EvidenceRef,
    GraphBatch,
    Manual,
    Qualifier,
    UseInstruction,
)
from kg_poc.ingest.extract.text import normalize
from kg_poc.ports import GraphIntegrity

SCHEMA: Final[tuple[LiteralString, ...]] = (
    "CREATE CONSTRAINT appliance_key IF NOT EXISTS FOR (n:Appliance) REQUIRE (n.release_id, n.id) IS UNIQUE",
    "CREATE CONSTRAINT feature_key IF NOT EXISTS FOR (n:Feature) REQUIRE (n.release_id, n.id) IS UNIQUE",
    "CREATE CONSTRAINT food_key IF NOT EXISTS FOR (n:Food) REQUIRE (n.release_id, n.id) IS UNIQUE",
    "CREATE CONSTRAINT mode_key IF NOT EXISTS FOR (n:Mode) REQUIRE (n.release_id, n.id) IS UNIQUE",
    "CREATE CONSTRAINT manual_key IF NOT EXISTS FOR (n:Manual) REQUIRE (n.release_id, n.version_id) IS UNIQUE",
    "CREATE CONSTRAINT instruction_key IF NOT EXISTS FOR (n:UseInstruction) REQUIRE (n.release_id, n.assertion_id) "
    "IS UNIQUE",
    "CREATE CONSTRAINT alias_key IF NOT EXISTS FOR (n:Alias) REQUIRE (n.release_id, n.kind, n.key) IS UNIQUE",
    "CREATE CONSTRAINT graph_artifact_key IF NOT EXISTS FOR (n:GraphArtifact) REQUIRE n.release_id IS UNIQUE",
    "CREATE INDEX instruction_scope IF NOT EXISTS FOR (n:UseInstruction) ON (n.release_id, n.region)",
)

_ENTITY_WRITE: Final[dict[EntityKind, LiteralString]] = {
    EntityKind.FOOD: "UNWIND $rows AS r MERGE (n:Food {release_id: $rel, id: r.id}) "
    "SET n.name = r.name, n.aliases = r.aliases",
    EntityKind.MODE: "UNWIND $rows AS r MERGE (n:Mode {release_id: $rel, id: r.id}) "
    "SET n.name = r.name, n.aliases = r.aliases",
    EntityKind.FEATURE: "UNWIND $rows AS r MERGE (n:Feature {release_id: $rel, id: r.id}) "
    "SET n.name = r.name, n.aliases = r.aliases",
    EntityKind.APPLIANCE: "UNWIND $rows AS r MERGE (n:Appliance {release_id: $rel, id: r.id}) "
    "SET n.name = r.name, n.aliases = r.aliases",
}

_ALIAS_WRITE: Final[dict[EntityKind, LiteralString]] = {
    EntityKind.FOOD: "UNWIND $rows AS r MATCH (e:Food {release_id: $rel, id: r.id}) UNWIND r.keys AS k "
    "MERGE (a:Alias {release_id: $rel, kind: 'Food', key: k}) MERGE (a)-[:NAMES]->(e)",
    EntityKind.MODE: "UNWIND $rows AS r MATCH (e:Mode {release_id: $rel, id: r.id}) UNWIND r.keys AS k "
    "MERGE (a:Alias {release_id: $rel, kind: 'Mode', key: k}) MERGE (a)-[:NAMES]->(e)",
    EntityKind.FEATURE: "UNWIND $rows AS r MATCH (e:Feature {release_id: $rel, id: r.id}) "
    "UNWIND r.keys AS k MERGE (a:Alias {release_id: $rel, kind: 'Feature', key: k}) MERGE (a)-[:NAMES]->(e)",
    EntityKind.APPLIANCE: "UNWIND $rows AS r MATCH (e:Appliance {release_id: $rel, id: r.id}) UNWIND r.keys AS k "
    "MERGE (a:Alias {release_id: $rel, kind: 'Appliance', key: k}) MERGE (a)-[:NAMES]->(e)",
}

_APPLIANCES: Final = (
    "UNWIND $rows AS r MERGE (p:Appliance {release_id: $rel, id: r.id}) "
    "SET p.name = r.name, p.category = r.category, p.region = r.region "
    "WITH p, r UNWIND r.feature_ids AS iid "
    "MATCH (i:Feature {release_id: $rel, id: iid}) MERGE (p)-[:HAS_FEATURE]->(i)"
)

_DOCUMENTS: Final = (
    "UNWIND $rows AS r MERGE (d:Manual {release_id: $rel, version_id: r.version_id}) "
    "SET d.doc_id = r.doc_id, d.version = r.version, d.appliance_id = r.appliance_id, d.region = r.region, "
    "d.sha256 = r.sha256, d.source_path = r.source_path, d.media_type = r.media_type, "
    "d.supersedes_version = r.supersedes_version "
    "WITH d, r MATCH (p:Appliance {release_id: $rel, id: r.appliance_id}) MERGE (p)-[:HAS_MANUAL]->(d)"
)

_INSTRUCTIONS: Final = (
    "UNWIND $rows AS r "
    "MATCH (p:Appliance {release_id: $rel, id: r.appliance_id}) "
    "MATCH (c:Food {release_id: $rel, id: r.food_id}) "
    "MATCH (t:Mode {release_id: $rel, id: r.mode_id}) "
    "MATCH (d:Manual {release_id: $rel, version_id: r.doc_version_id}) "
    "MERGE (u:UseInstruction {release_id: $rel, assertion_id: r.assertion_id}) "
    "SET u += r.props "
    "MERGE (u)-[:FOR_APPLIANCE]->(p) MERGE (u)-[:FOR_FOOD]->(c) MERGE (u)-[:IN_MODE]->(t) MERGE (u)-[:STATED_IN]->(d)"
)

_MARK_COMPLETE: Final = (
    "MERGE (g:GraphArtifact {release_id: $rel}) SET g.instructions = $instructions, g.entities = $entities"
)

_DELETE: Final = (
    "MATCH (n) WHERE n.release_id = $rel AND any(l IN labels(n) WHERE l IN $labels) "
    "CALL (n) { DETACH DELETE n } IN TRANSACTIONS OF 1000 ROWS"
)
_GRAPH_LABELS: Final = [
    "Appliance",
    "Feature",
    "Food",
    "Mode",
    "Manual",
    "UseInstruction",
    "Alias",
    "GraphArtifact",
]

# Reset also removes release-scoped nodes written by an older schema version (any node with a release_id), so a
# renamed node label can never leave stale facts behind in the dedicated POC database.
_RESET: Final = (
    "MATCH (n) WHERE n.release_id IS NOT NULL OR any(l IN labels(n) WHERE l IN $labels) "
    "CALL (n) { DETACH DELETE n } IN TRANSACTIONS OF 1000 ROWS"
)

_HAS_RELEASE: Final = "MATCH (g:GraphArtifact {release_id: $rel}) RETURN count(g) > 0 AS ok"

_FIND_ENTITIES: Final = (
    "MATCH (a:Alias {release_id: $rel, kind: $kind, key: $key})-[:NAMES]->(e) "
    "RETURN e.id AS id, e.name AS name, coalesce(e.aliases, []) AS aliases ORDER BY id"
)

_APPLIANCE_NAME: Final = "MATCH (p:Appliance {release_id: $rel, id: $id}) RETURN p.name AS name"

# The serving tool: fixed relationship types and direction from UseInstruction outwards.
_FIND_GUIDANCE: Final = (
    "MATCH (u:UseInstruction {release_id: $rel})-[:FOR_FOOD]->(:Food {release_id: $rel, id: $food}) "
    "MATCH (u)-[:IN_MODE]->(:Mode {release_id: $rel, id: $mode}) "
    "MATCH (u)-[:FOR_APPLIANCE]->(:Appliance {release_id: $rel}) "
    "MATCH (u)-[:STATED_IN]->(:Manual {release_id: $rel}) "
    "WHERE $region IS NULL OR u.region = $region "
    "RETURN properties(u) AS u ORDER BY u.appliance_id, toLower(u.accessory), u.page, u.row"
)

_MANUALS_FOR_APPLIANCE: Final = (
    "MATCH (:Appliance {release_id: $rel, id: $id})-[:HAS_MANUAL]->(d:Manual {release_id: $rel}) "
    "RETURN properties(d) AS d ORDER BY d.version_id"
)

_ALL_INSTRUCTIONS: Final = (
    "MATCH (u:UseInstruction {release_id: $rel}) RETURN properties(u) AS u "
    "ORDER BY u.appliance_id, toLower(u.accessory), u.page, u.row"
)

_INTEGRITY: Final = (
    "CALL () { MATCH (u:UseInstruction {release_id: $rel}) RETURN count(u) AS instructions } "
    "CALL () { MATCH (u:UseInstruction {release_id: $rel}) "
    "  WHERE NOT ((u)-[:FOR_APPLIANCE]->(:Appliance)) OR NOT ((u)-[:FOR_FOOD]->(:Food)) "
    "     OR NOT ((u)-[:IN_MODE]->(:Mode)) OR NOT ((u)-[:STATED_IN]->(:Manual)) "
    "  RETURN count(u) AS incomplete } "
    "CALL () { MATCH (e) WHERE e.release_id = $rel AND (e:Appliance OR e:Food OR e:Mode OR e:Feature) "
    "  RETURN count(e) AS entities } "
    "CALL () { MATCH (d:Manual {release_id: $rel}) RETURN count(d) AS documents } "
    "CALL () { MATCH (a)-[r]->(b) WHERE a.release_id = $rel AND b.release_id = $rel "
    "  RETURN collect(DISTINCT type(r)) AS types } "
    "RETURN instructions, incomplete, entities, documents, types"
)


def _instruction_props(u: UseInstruction) -> dict[str, Any]:
    """Map an instruction to its node properties."""
    e = u.evidence
    return {
        "appliance_id": u.appliance_id,
        "food_id": u.food_id,
        "mode_id": u.mode_id,
        "region": u.region,
        "temperature_text": u.temperature_text,
        "temperature_value": u.temperature_value,
        "unit": u.unit,
        "accessory": u.accessory,
        "cook_time": u.cook_time,
        "qualifier_markers": [q.marker for q in u.qualifiers],
        "qualifier_texts": [q.text or "" for q in u.qualifiers],
        "doc_version_id": e.doc_version_id,
        "sha256": e.sha256,
        "page": e.page,
        "section": e.section,
        "row": e.row,
        "passage_id": u.passage_id,
        "food_mention": u.food_mention,
        "mode_mention": u.mode_mention,
        "extraction_run": u.extraction_run,
    }


def instruction_from_props(p: dict[str, Any]) -> UseInstruction:
    """Rebuild an instruction from its node properties."""
    markers = list(p.get("qualifier_markers") or [])
    texts = list(p.get("qualifier_texts") or [])
    return UseInstruction(
        assertion_id=str(p["assertion_id"]),
        appliance_id=str(p["appliance_id"]),
        food_id=str(p["food_id"]),
        mode_id=str(p["mode_id"]),
        region=str(p["region"]),
        temperature_text=str(p["temperature_text"]),
        temperature_value=float(p["temperature_value"]),
        unit=str(p["unit"]),
        accessory=str(p["accessory"]),
        cook_time=str(p["cook_time"]),
        qualifiers=tuple(Qualifier(m, t or None) for m, t in zip(markers, texts, strict=True)),
        evidence=EvidenceRef(
            str(p["doc_version_id"]),
            str(p["sha256"]),
            int(p["page"]),
            str(p["section"]),
            int(p["row"]) if p.get("row") is not None else None,
        ),
        passage_id=str(p["passage_id"]),
        food_mention=str(p["food_mention"]),
        mode_mention=str(p["mode_mention"]),
        extraction_run=str(p["extraction_run"]),
    )


def _document_from_props(p: dict[str, Any]) -> Manual:
    """Rebuild a manual from its node properties."""
    return Manual(
        doc_id=str(p["doc_id"]),
        version=str(p["version"]),
        appliance_id=str(p["appliance_id"]),
        region=str(p["region"]),
        sha256=str(p["sha256"]),
        source_path=str(p["source_path"]),
        media_type=str(p["media_type"]),
        supersedes_version=p.get("supersedes_version"),
    )


def _entity_row(e: Entity) -> dict[str, Any]:
    """Map an entity to its database row."""
    return {
        "id": e.id,
        "name": e.name,
        "aliases": list(e.aliases),
        "keys": sorted({normalize(n) for n in e.all_names()}),
    }


def _appliance_row(p: Appliance) -> dict[str, Any]:
    """Map an appliance entity to its database row."""
    return {
        "id": p.id,
        "name": p.name,
        "category": p.category,
        "region": p.region,
        "feature_ids": list(p.feature_ids),
    }


def _document_row(d: Manual) -> dict[str, Any]:
    """Map a manual to its database row."""
    return {
        "version_id": d.version_id,
        "doc_id": d.doc_id,
        "version": d.version,
        "appliance_id": d.appliance_id,
        "region": d.region,
        "sha256": d.sha256,
        "source_path": d.source_path,
        "media_type": d.media_type,
        "supersedes_version": d.supersedes_version,
    }


def _instruction_row(u: UseInstruction) -> dict[str, Any]:
    """Map an instruction to its database row."""
    return {
        "assertion_id": u.assertion_id,
        "appliance_id": u.appliance_id,
        "food_id": u.food_id,
        "mode_id": u.mode_id,
        "doc_version_id": u.evidence.doc_version_id,
        "props": _instruction_props(u),
    }


class Neo4jGraphStore:
    """Implements GraphWriter, EntityLookup, GuidanceQuery and GraphInspector against one Neo4j database."""

    def __init__(self, driver: Driver, database: str = "neo4j") -> None:
        """Create the Neo4j graph store."""
        self._driver = driver
        self._db = database

    def ensure_schema(self) -> None:
        """Nothing to create in memory."""
        for statement in SCHEMA:
            self._driver.execute_query(statement, database_=self._db)
        self._driver.execute_query("CALL db.awaitIndexes(120)", database_=self._db)

    def write(self, release_id: str, batch: GraphBatch) -> None:
        """Write one release's nodes and relationships into the graph."""
        with self._driver.session(database=self._db) as session:
            session.execute_write(self._write_tx, release_id, batch)

    @staticmethod
    def _write_tx(tx: ManagedTransaction, rel: str, batch: GraphBatch) -> None:
        """Write the batch inside one transaction."""
        # One transaction: a failed load leaves no partial release, and the completion marker is written last.
        for kind in (EntityKind.FEATURE, EntityKind.FOOD, EntityKind.MODE, EntityKind.APPLIANCE):
            rows = [_entity_row(e) for e in batch.entities if e.kind == kind]
            if rows:
                tx.run(_ENTITY_WRITE[kind], rows=rows, rel=rel).consume()
                tx.run(_ALIAS_WRITE[kind], rows=rows, rel=rel).consume()
        tx.run(_APPLIANCES, rel=rel, rows=[_appliance_row(p) for p in batch.appliances]).consume()
        tx.run(_DOCUMENTS, rel=rel, rows=[_document_row(d) for d in batch.documents]).consume()
        tx.run(_INSTRUCTIONS, rel=rel, rows=[_instruction_row(u) for u in batch.instructions]).consume()
        tx.run(_MARK_COMPLETE, rel=rel, instructions=len(batch.instructions), entities=len(batch.entities)).consume()

    def delete_release(self, release_id: str) -> None:
        """Delete everything stored for one release."""
        with self._driver.session(database=self._db) as session:
            session.run(_DELETE, rel=release_id, labels=_GRAPH_LABELS).consume()

    def reset_all(self) -> None:
        """Delete everything this store holds, so the next run starts clean."""
        with self._driver.session(database=self._db) as session:
            session.run(_RESET, labels=_GRAPH_LABELS).consume()

    def has_release(self, release_id: str) -> bool:
        """Return whether anything is stored for the release."""
        records = self._driver.execute_query(_HAS_RELEASE, rel=release_id, database_=self._db).records
        return bool(records[0]["ok"])

    def find_entities(self, release_id: str, kind: EntityKind, name: str) -> list[Entity]:
        """Find entities of one kind whose name matches the text."""
        records = self._driver.execute_query(
            _FIND_ENTITIES, rel=release_id, kind=kind.value, key=normalize(name), database_=self._db
        ).records
        return [Entity(kind=kind, id=r["id"], name=r["name"], aliases=tuple(r["aliases"])) for r in records]

    def appliance_name(self, release_id: str, appliance_id: str) -> str | None:
        """Return the display name of an appliance, or None when it is unknown."""
        records = self._driver.execute_query(
            _APPLIANCE_NAME, rel=release_id, id=appliance_id, database_=self._db
        ).records
        return str(records[0]["name"]) if records else None

    def find_guidance(self, release_id: str, food_id: str, mode_id: str, region: str | None) -> list[UseInstruction]:
        """Find the checked instructions for a food in a mode, filtered by region."""
        records = self._driver.execute_query(
            _FIND_GUIDANCE, rel=release_id, food=food_id, mode=mode_id, region=region, database_=self._db
        ).records
        return [instruction_from_props(dict(r["u"])) for r in records]

    def manuals_for_appliance(self, release_id: str, appliance_id: str) -> list[Manual]:
        """Return the manuals that document an appliance."""
        records = self._driver.execute_query(
            _MANUALS_FOR_APPLIANCE, rel=release_id, id=appliance_id, database_=self._db
        ).records
        return [_document_from_props(dict(r["d"])) for r in records]

    def integrity(self, release_id: str) -> GraphIntegrity:
        """Count the nodes and relationships of a release and list any broken links."""
        r = self._driver.execute_query(_INTEGRITY, rel=release_id, database_=self._db).records[0]
        return GraphIntegrity(
            instructions=int(r["instructions"]),
            incomplete_instructions=int(r["incomplete"]),
            entities=int(r["entities"]),
            documents=int(r["documents"]),
            relationship_types=tuple(sorted(str(t) for t in r["types"])),
        )

    def instructions(self, release_id: str) -> list[UseInstruction]:
        """Return every use instruction stored for the release."""
        records = self._driver.execute_query(_ALL_INSTRUCTIONS, rel=release_id, database_=self._db).records
        return [instruction_from_props(dict(r["u"])) for r in records]
