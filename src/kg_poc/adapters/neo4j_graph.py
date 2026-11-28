"""Neo4j graph store: schema, release-scoped writes and the narrow, parameterized serving queries.

Every statement is a constant string. Values travel only as parameters; node labels and relationship types come
from the ontology contract and are written into the constants, never assembled from input data.
"""

from __future__ import annotations

from typing import Any, Final, LiteralString

from neo4j import Driver, ManagedTransaction

from kg_poc.domain.model import (
    Entity,
    EntityKind,
    EvidenceRef,
    GraphBatch,
    LabelDocument,
    Qualifier,
    UseInstruction,
)
from kg_poc.ingest.extract.text import normalize
from kg_poc.ports import GraphIntegrity

SCHEMA: Final[tuple[LiteralString, ...]] = (
    "CREATE CONSTRAINT product_key IF NOT EXISTS FOR (n:Product) REQUIRE (n.release_id, n.id) IS UNIQUE",
    "CREATE CONSTRAINT ingredient_key IF NOT EXISTS FOR (n:ActiveIngredient) REQUIRE (n.release_id, n.id) IS UNIQUE",
    "CREATE CONSTRAINT crop_key IF NOT EXISTS FOR (n:Crop) REQUIRE (n.release_id, n.id) IS UNIQUE",
    "CREATE CONSTRAINT pest_key IF NOT EXISTS FOR (n:Pest) REQUIRE (n.release_id, n.id) IS UNIQUE",
    "CREATE CONSTRAINT label_key IF NOT EXISTS FOR (n:LabelDocument) REQUIRE (n.release_id, n.version_id) IS UNIQUE",
    "CREATE CONSTRAINT instruction_key IF NOT EXISTS FOR (n:UseInstruction) REQUIRE (n.release_id, n.assertion_id) "
    "IS UNIQUE",
    "CREATE CONSTRAINT alias_key IF NOT EXISTS FOR (n:Alias) REQUIRE (n.release_id, n.kind, n.key) IS UNIQUE",
    "CREATE CONSTRAINT graph_artifact_key IF NOT EXISTS FOR (n:GraphArtifact) REQUIRE n.release_id IS UNIQUE",
    "CREATE INDEX instruction_scope IF NOT EXISTS FOR (n:UseInstruction) ON (n.release_id, n.market)",
)

_ENTITY_WRITE: Final[dict[EntityKind, LiteralString]] = {
    EntityKind.CROP: "UNWIND $rows AS r MERGE (n:Crop {release_id: $rel, id: r.id}) "
    "SET n.name = r.name, n.aliases = r.aliases",
    EntityKind.PEST: "UNWIND $rows AS r MERGE (n:Pest {release_id: $rel, id: r.id}) "
    "SET n.name = r.name, n.aliases = r.aliases",
    EntityKind.INGREDIENT: "UNWIND $rows AS r MERGE (n:ActiveIngredient {release_id: $rel, id: r.id}) "
    "SET n.name = r.name, n.aliases = r.aliases",
    EntityKind.PRODUCT: "UNWIND $rows AS r MERGE (n:Product {release_id: $rel, id: r.id}) "
    "SET n.name = r.name, n.aliases = r.aliases",
}

_ALIAS_WRITE: Final[dict[EntityKind, LiteralString]] = {
    EntityKind.CROP: "UNWIND $rows AS r MATCH (e:Crop {release_id: $rel, id: r.id}) UNWIND r.keys AS k "
    "MERGE (a:Alias {release_id: $rel, kind: 'Crop', key: k}) MERGE (a)-[:NAMES]->(e)",
    EntityKind.PEST: "UNWIND $rows AS r MATCH (e:Pest {release_id: $rel, id: r.id}) UNWIND r.keys AS k "
    "MERGE (a:Alias {release_id: $rel, kind: 'Pest', key: k}) MERGE (a)-[:NAMES]->(e)",
    EntityKind.INGREDIENT: "UNWIND $rows AS r MATCH (e:ActiveIngredient {release_id: $rel, id: r.id}) "
    "UNWIND r.keys AS k MERGE (a:Alias {release_id: $rel, kind: 'ActiveIngredient', key: k}) MERGE (a)-[:NAMES]->(e)",
    EntityKind.PRODUCT: "UNWIND $rows AS r MATCH (e:Product {release_id: $rel, id: r.id}) UNWIND r.keys AS k "
    "MERGE (a:Alias {release_id: $rel, kind: 'Product', key: k}) MERGE (a)-[:NAMES]->(e)",
}

_PRODUCTS: Final = (
    "UNWIND $rows AS r MERGE (p:Product {release_id: $rel, id: r.id}) "
    "SET p.name = r.name, p.formulation = r.formulation, p.market = r.market "
    "WITH p, r UNWIND r.ingredient_ids AS iid "
    "MATCH (i:ActiveIngredient {release_id: $rel, id: iid}) MERGE (p)-[:CONTAINS]->(i)"
)

_DOCUMENTS: Final = (
    "UNWIND $rows AS r MERGE (d:LabelDocument {release_id: $rel, version_id: r.version_id}) "
    "SET d.doc_id = r.doc_id, d.version = r.version, d.product_id = r.product_id, d.market = r.market, "
    "d.sha256 = r.sha256, d.source_path = r.source_path, d.media_type = r.media_type, "
    "d.supersedes_version = r.supersedes_version "
    "WITH d, r MATCH (p:Product {release_id: $rel, id: r.product_id}) MERGE (p)-[:HAS_LABEL]->(d)"
)

_INSTRUCTIONS: Final = (
    "UNWIND $rows AS r "
    "MATCH (p:Product {release_id: $rel, id: r.product_id}) "
    "MATCH (c:Crop {release_id: $rel, id: r.crop_id}) "
    "MATCH (t:Pest {release_id: $rel, id: r.pest_id}) "
    "MATCH (d:LabelDocument {release_id: $rel, version_id: r.doc_version_id}) "
    "MERGE (u:UseInstruction {release_id: $rel, assertion_id: r.assertion_id}) "
    "SET u += r.props "
    "MERGE (u)-[:FOR_PRODUCT]->(p) MERGE (u)-[:ON_CROP]->(c) MERGE (u)-[:TARGETS]->(t) MERGE (u)-[:STATED_IN]->(d)"
)

_MARK_COMPLETE: Final = (
    "MERGE (g:GraphArtifact {release_id: $rel}) SET g.instructions = $instructions, g.entities = $entities"
)

_DELETE: Final = (
    "MATCH (n) WHERE n.release_id = $rel AND any(l IN labels(n) WHERE l IN $labels) "
    "CALL (n) { DETACH DELETE n } IN TRANSACTIONS OF 1000 ROWS"
)
_GRAPH_LABELS: Final = [
    "Product",
    "ActiveIngredient",
    "Crop",
    "Pest",
    "LabelDocument",
    "UseInstruction",
    "Alias",
    "GraphArtifact",
]

_RESET: Final = (
    "MATCH (n) WHERE any(l IN labels(n) WHERE l IN $labels) CALL (n) { DETACH DELETE n } IN TRANSACTIONS OF 1000 ROWS"
)

_HAS_RELEASE: Final = "MATCH (g:GraphArtifact {release_id: $rel}) RETURN count(g) > 0 AS ok"

_FIND_ENTITIES: Final = (
    "MATCH (a:Alias {release_id: $rel, kind: $kind, key: $key})-[:NAMES]->(e) "
    "RETURN e.id AS id, e.name AS name, coalesce(e.aliases, []) AS aliases ORDER BY id"
)

_PRODUCT_NAME: Final = "MATCH (p:Product {release_id: $rel, id: $id}) RETURN p.name AS name"

# The serving tool: fixed relationship types and direction from UseInstruction outwards.
_FIND_GUIDANCE: Final = (
    "MATCH (u:UseInstruction {release_id: $rel})-[:ON_CROP]->(:Crop {release_id: $rel, id: $crop}) "
    "MATCH (u)-[:TARGETS]->(:Pest {release_id: $rel, id: $pest}) "
    "MATCH (u)-[:FOR_PRODUCT]->(:Product {release_id: $rel}) "
    "MATCH (u)-[:STATED_IN]->(:LabelDocument {release_id: $rel}) "
    "WHERE $market IS NULL OR u.market = $market "
    "RETURN properties(u) AS u ORDER BY u.product_id, toLower(u.method), u.page, u.row"
)

_LABELS_FOR_PRODUCT: Final = (
    "MATCH (:Product {release_id: $rel, id: $id})-[:HAS_LABEL]->(d:LabelDocument {release_id: $rel}) "
    "RETURN properties(d) AS d ORDER BY d.version_id"
)

_ALL_INSTRUCTIONS: Final = (
    "MATCH (u:UseInstruction {release_id: $rel}) RETURN properties(u) AS u "
    "ORDER BY u.product_id, toLower(u.method), u.page, u.row"
)

_INTEGRITY: Final = (
    "CALL () { MATCH (u:UseInstruction {release_id: $rel}) RETURN count(u) AS instructions } "
    "CALL () { MATCH (u:UseInstruction {release_id: $rel}) "
    "  WHERE NOT ((u)-[:FOR_PRODUCT]->(:Product)) OR NOT ((u)-[:ON_CROP]->(:Crop)) "
    "     OR NOT ((u)-[:TARGETS]->(:Pest)) OR NOT ((u)-[:STATED_IN]->(:LabelDocument)) "
    "  RETURN count(u) AS incomplete } "
    "CALL () { MATCH (e) WHERE e.release_id = $rel AND (e:Product OR e:Crop OR e:Pest OR e:ActiveIngredient) "
    "  RETURN count(e) AS entities } "
    "CALL () { MATCH (d:LabelDocument {release_id: $rel}) RETURN count(d) AS documents } "
    "CALL () { MATCH (a)-[r]->(b) WHERE a.release_id = $rel AND b.release_id = $rel "
    "  RETURN collect(DISTINCT type(r)) AS types } "
    "RETURN instructions, incomplete, entities, documents, types"
)


def _instruction_props(u: UseInstruction) -> dict[str, Any]:
    e = u.evidence
    return {
        "product_id": u.product_id,
        "crop_id": u.crop_id,
        "pest_id": u.pest_id,
        "market": u.market,
        "rate_text": u.rate_text,
        "rate_value": u.rate_value,
        "unit": u.unit,
        "method": u.method,
        "timing": u.timing,
        "qualifier_markers": [q.marker for q in u.qualifiers],
        "qualifier_texts": [q.text or "" for q in u.qualifiers],
        "doc_version_id": e.doc_version_id,
        "sha256": e.sha256,
        "page": e.page,
        "section": e.section,
        "row": e.row,
        "passage_id": u.passage_id,
        "crop_mention": u.crop_mention,
        "pest_mention": u.pest_mention,
        "extraction_run": u.extraction_run,
    }


def instruction_from_props(p: dict[str, Any]) -> UseInstruction:
    markers = list(p.get("qualifier_markers") or [])
    texts = list(p.get("qualifier_texts") or [])
    return UseInstruction(
        assertion_id=str(p["assertion_id"]),
        product_id=str(p["product_id"]),
        crop_id=str(p["crop_id"]),
        pest_id=str(p["pest_id"]),
        market=str(p["market"]),
        rate_text=str(p["rate_text"]),
        rate_value=float(p["rate_value"]),
        unit=str(p["unit"]),
        method=str(p["method"]),
        timing=str(p["timing"]),
        qualifiers=tuple(Qualifier(m, t or None) for m, t in zip(markers, texts, strict=True)),
        evidence=EvidenceRef(
            str(p["doc_version_id"]),
            str(p["sha256"]),
            int(p["page"]),
            str(p["section"]),
            int(p["row"]) if p.get("row") is not None else None,
        ),
        passage_id=str(p["passage_id"]),
        crop_mention=str(p["crop_mention"]),
        pest_mention=str(p["pest_mention"]),
        extraction_run=str(p["extraction_run"]),
    )


def _document_from_props(p: dict[str, Any]) -> LabelDocument:
    return LabelDocument(
        doc_id=str(p["doc_id"]),
        version=str(p["version"]),
        product_id=str(p["product_id"]),
        market=str(p["market"]),
        sha256=str(p["sha256"]),
        source_path=str(p["source_path"]),
        media_type=str(p["media_type"]),
        supersedes_version=p.get("supersedes_version"),
    )


class Neo4jGraphStore:
    """Implements GraphWriter, EntityLookup, GuidanceQuery and GraphInspector against one Neo4j database."""

    def __init__(self, driver: Driver, database: str = "neo4j") -> None:
        self._driver = driver
        self._db = database

    def ensure_schema(self) -> None:
        for statement in SCHEMA:
            self._driver.execute_query(statement, database_=self._db)
        self._driver.execute_query("CALL db.awaitIndexes(120)", database_=self._db)

    def write(self, release_id: str, batch: GraphBatch) -> None:
        with self._driver.session(database=self._db) as session:
            session.execute_write(self._write_tx, release_id, batch)

    @staticmethod
    def _write_tx(tx: ManagedTransaction, rel: str, batch: GraphBatch) -> None:
        # One transaction: a failed load leaves no partial release, and the completion marker is written last.
        for kind in (EntityKind.INGREDIENT, EntityKind.CROP, EntityKind.PEST, EntityKind.PRODUCT):
            rows = [
                {
                    "id": e.id,
                    "name": e.name,
                    "aliases": list(e.aliases),
                    "keys": sorted({normalize(n) for n in e.all_names()}),
                }
                for e in batch.entities
                if e.kind == kind
            ]
            if rows:
                tx.run(_ENTITY_WRITE[kind], rows=rows, rel=rel).consume()
                tx.run(_ALIAS_WRITE[kind], rows=rows, rel=rel).consume()
        tx.run(
            _PRODUCTS,
            rel=rel,
            rows=[
                {
                    "id": p.id,
                    "name": p.name,
                    "formulation": p.formulation,
                    "market": p.market,
                    "ingredient_ids": list(p.ingredient_ids),
                }
                for p in batch.products
            ],
        ).consume()
        tx.run(
            _DOCUMENTS,
            rel=rel,
            rows=[
                {
                    "version_id": d.version_id,
                    "doc_id": d.doc_id,
                    "version": d.version,
                    "product_id": d.product_id,
                    "market": d.market,
                    "sha256": d.sha256,
                    "source_path": d.source_path,
                    "media_type": d.media_type,
                    "supersedes_version": d.supersedes_version,
                }
                for d in batch.documents
            ],
        ).consume()
        tx.run(
            _INSTRUCTIONS,
            rel=rel,
            rows=[
                {
                    "assertion_id": u.assertion_id,
                    "product_id": u.product_id,
                    "crop_id": u.crop_id,
                    "pest_id": u.pest_id,
                    "doc_version_id": u.evidence.doc_version_id,
                    "props": _instruction_props(u),
                }
                for u in batch.instructions
            ],
        ).consume()
        tx.run(_MARK_COMPLETE, rel=rel, instructions=len(batch.instructions), entities=len(batch.entities)).consume()

    def delete_release(self, release_id: str) -> None:
        with self._driver.session(database=self._db) as session:
            session.run(_DELETE, rel=release_id, labels=_GRAPH_LABELS).consume()

    def reset_all(self) -> None:
        with self._driver.session(database=self._db) as session:
            session.run(_RESET, labels=_GRAPH_LABELS).consume()

    def has_release(self, release_id: str) -> bool:
        records = self._driver.execute_query(_HAS_RELEASE, rel=release_id, database_=self._db).records
        return bool(records[0]["ok"])

    def find_entities(self, release_id: str, kind: EntityKind, name: str) -> list[Entity]:
        records = self._driver.execute_query(
            _FIND_ENTITIES, rel=release_id, kind=kind.value, key=normalize(name), database_=self._db
        ).records
        return [Entity(kind=kind, id=r["id"], name=r["name"], aliases=tuple(r["aliases"])) for r in records]

    def product_name(self, release_id: str, product_id: str) -> str | None:
        records = self._driver.execute_query(_PRODUCT_NAME, rel=release_id, id=product_id, database_=self._db).records
        return str(records[0]["name"]) if records else None

    def find_guidance(self, release_id: str, crop_id: str, pest_id: str, market: str | None) -> list[UseInstruction]:
        records = self._driver.execute_query(
            _FIND_GUIDANCE, rel=release_id, crop=crop_id, pest=pest_id, market=market, database_=self._db
        ).records
        return [instruction_from_props(dict(r["u"])) for r in records]

    def labels_for_product(self, release_id: str, product_id: str) -> list[LabelDocument]:
        records = self._driver.execute_query(
            _LABELS_FOR_PRODUCT, rel=release_id, id=product_id, database_=self._db
        ).records
        return [_document_from_props(dict(r["d"])) for r in records]

    def integrity(self, release_id: str) -> GraphIntegrity:
        r = self._driver.execute_query(_INTEGRITY, rel=release_id, database_=self._db).records[0]
        return GraphIntegrity(
            instructions=int(r["instructions"]),
            incomplete_instructions=int(r["incomplete"]),
            entities=int(r["entities"]),
            documents=int(r["documents"]),
            relationship_types=tuple(sorted(str(t) for t in r["types"])),
        )

    def instructions(self, release_id: str) -> list[UseInstruction]:
        records = self._driver.execute_query(_ALL_INSTRUCTIONS, rel=release_id, database_=self._db).records
        return [instruction_from_props(dict(r["u"])) for r in records]
