"""Neo4j corpus store: the lexical graph (Document, Section, Chunk, Table, Figure, Form).

Every write is a MERGE on an id, so re-running a batch never duplicates. Uniqueness constraints work in Community;
the "existence" rules (a Chunk must have a page) are checked by ``problems()`` after each write instead.
"""

from __future__ import annotations

import itertools
import json
from collections.abc import Sequence
from typing import Any, Final, LiteralString

from neo4j import Driver

from kg_poc.docint.model import Artifact, Chunk, CorpusBuild, DocumentRecord, Section

SCHEMA: Final[tuple[LiteralString, ...]] = (
    "CREATE CONSTRAINT doc_id IF NOT EXISTS FOR (n:Document) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT section_id IF NOT EXISTS FOR (n:Section) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT chunk_id IF NOT EXISTS FOR (n:Chunk) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT table_id IF NOT EXISTS FOR (n:Table) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT figure_id IF NOT EXISTS FOR (n:Figure) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT form_id IF NOT EXISTS FOR (n:Form) REQUIRE n.id IS UNIQUE",
    "CREATE INDEX chunk_doc IF NOT EXISTS FOR (n:Chunk) ON (n.doc_id)",
    "CREATE INDEX document_key IF NOT EXISTS FOR (n:Document) ON (n.key)",
    "CREATE FULLTEXT INDEX chunk_text IF NOT EXISTS FOR (n:Chunk) ON EACH [n.text, n.context_line]",
)
DROPS: Final[tuple[LiteralString, ...]] = (
    "DROP CONSTRAINT doc_id IF EXISTS",
    "DROP CONSTRAINT section_id IF EXISTS",
    "DROP CONSTRAINT chunk_id IF EXISTS",
    "DROP CONSTRAINT table_id IF EXISTS",
    "DROP CONSTRAINT figure_id IF EXISTS",
    "DROP CONSTRAINT form_id IF EXISTS",
    "DROP INDEX chunk_doc IF EXISTS",
    "DROP INDEX document_key IF EXISTS",
    "DROP INDEX chunk_text IF EXISTS",
)
_COUNTS: Final[tuple[tuple[str, LiteralString], ...]] = (
    ("Document", "MATCH (n:Document) RETURN count(n) AS n"),
    ("Section", "MATCH (n:Section) RETURN count(n) AS n"),
    ("Chunk", "MATCH (n:Chunk) RETURN count(n) AS n"),
    ("Table", "MATCH (n:Table) RETURN count(n) AS n"),
    ("Figure", "MATCH (n:Figure) RETURN count(n) AS n"),
    ("Form", "MATCH (n:Form) RETURN count(n) AS n"),
)

_DELETE_DOCS: Final[LiteralString] = (
    "MATCH (n) WHERE (n:Section OR n:Chunk OR n:Table OR n:Figure OR n:Form) AND n.doc_id IN $ids "
    "CALL (n) { DETACH DELETE n } IN TRANSACTIONS OF 1000 ROWS"
)
_DELETE_DOC_NODES: Final[LiteralString] = "MATCH (d:Document) WHERE d.id IN $ids DETACH DELETE d"
_RESET: Final[LiteralString] = (
    "MATCH (n) WHERE n:Document OR n:Section OR n:Chunk OR n:Table OR n:Figure OR n:Form "
    "CALL (n) { DETACH DELETE n } IN TRANSACTIONS OF 1000 ROWS"
)
_WRITE_DOCS: Final[LiteralString] = (
    "UNWIND $rows AS r MERGE (d:Document {id: r.id}) "
    "SET d.key = r.key, d.title = r.title, d.path = r.path, d.type = r.type, d.version = r.version, "
    "d.sha256 = r.sha256, d.parser = r.parser, d.valid_from = r.valid_from, d.valid_to = r.valid_to, "
    "d.parent_id = r.parent_id, d.metadata_json = r.metadata_json"
)
_WRITE_SECTIONS: Final[LiteralString] = (
    "UNWIND $rows AS r MERGE (s:Section {id: r.id}) "
    "SET s.doc_id = r.doc_id, s.title = r.title, s.level = r.level, s.page_start = r.page_start, s.order = r.order "
    "WITH s, r MATCH (d:Document {id: r.doc_id}) MERGE (d)-[:HAS_SECTION]->(s)"
)
_WRITE_CHUNKS: Final[LiteralString] = (
    "UNWIND $rows AS r MERGE (c:Chunk {id: r.id}) "
    "SET c.doc_id = r.doc_id, c.text = r.text, c.context_line = r.context_line, c.page = r.page, c.box = r.box, "
    "c.order = r.order, c.kind = r.kind, c.hidden = r.hidden, c.quality = r.quality, "
    "c.embedding_model = r.embedding_model "
    "WITH c, r MATCH (s:Section {id: r.section_id}) MERGE (s)-[:HAS_CHUNK]->(c)"
)
_WRITE_NEXT: Final[LiteralString] = (
    "UNWIND $pairs AS p MATCH (a:Chunk {id: p.a}), (b:Chunk {id: p.b}) MERGE (a)-[:NEXT]->(b)"
)
_ARTIFACT_TAIL: Final = (
    "SET t.doc_id = r.doc_id, t.page = r.page, t.box = r.box, t.summary = r.summary, t.data_json = r.data_json, "
    "t.quality = r.quality WITH t, r MATCH (s:Section {id: r.section_id}) "
)
_WRITE_TABLES: Final[LiteralString] = (
    "UNWIND $rows AS r MERGE (t:Table {id: r.id}) " + _ARTIFACT_TAIL + "MERGE (s)-[:HAS_TABLE]->(t) "
    "WITH t, r MATCH (c:Chunk {id: r.chunk_id}) MERGE (c)-[:SUMMARIZES]->(t)"
)
_WRITE_FIGURES: Final[LiteralString] = (
    "UNWIND $rows AS r MERGE (t:Figure {id: r.id}) " + _ARTIFACT_TAIL + "MERGE (s)-[:HAS_FIGURE]->(t) "
    "WITH t, r MATCH (c:Chunk {id: r.chunk_id}) MERGE (c)-[:SUMMARIZES]->(t)"
)
_WRITE_FORMS: Final[LiteralString] = (
    "UNWIND $rows AS r MERGE (t:Form {id: r.id}) " + _ARTIFACT_TAIL + "MERGE (s)-[:HAS_FORM]->(t) "
    "WITH t, r MATCH (c:Chunk {id: r.chunk_id}) MERGE (c)-[:SUMMARIZES]->(t)"
)
_DOCUMENTS: Final[LiteralString] = (
    "MATCH (d:Document) WHERE $day IS NULL OR ((d.valid_from IS NULL OR d.valid_from <= $day) "
    "AND (d.valid_to IS NULL OR d.valid_to >= $day)) RETURN properties(d) AS p ORDER BY d.id"
)
_CHUNKS: Final[LiteralString] = "MATCH (c:Chunk {doc_id: $id}) RETURN properties(c) AS p ORDER BY c.order"
_SECTIONS: Final[LiteralString] = "MATCH (s:Section {doc_id: $id}) RETURN properties(s) AS p ORDER BY s.order"
_ARTIFACTS: Final[LiteralString] = (
    "MATCH (a) WHERE (a:Table OR a:Figure OR a:Form) AND a.doc_id = $id "
    "OPTIONAL MATCH (s:Section)-[:HAS_TABLE|HAS_FIGURE|HAS_FORM]->(a) OPTIONAL MATCH (c:Chunk)-[:SUMMARIZES]->(a) "
    "RETURN labels(a)[0] AS kind, properties(a) AS p, s.id AS section_id, c.id AS chunk_id ORDER BY a.id"
)
_DOC_METADATA: Final[LiteralString] = "MATCH (d:Document {id: $id}) RETURN d.metadata_json AS m"
_SET_DOC_METADATA: Final[LiteralString] = "MATCH (d:Document {id: $id}) SET d.metadata_json = $m RETURN d.id AS id"
_MARK_EMBEDDED: Final[LiteralString] = "MATCH (c:Chunk) WHERE c.id IN $ids SET c.embedding_model = $model"
_NEXT_COUNT: Final[LiteralString] = "MATCH (:Chunk)-[r:NEXT]->(:Chunk) RETURN count(r) AS n"
_PROBLEMS: Final[tuple[tuple[str, LiteralString], ...]] = (
    ("chunk {} has no page", "MATCH (c:Chunk) WHERE c.page IS NULL OR c.page < 1 RETURN c.id AS id"),
    (
        "chunk {} has no section",
        "MATCH (c:Chunk) WHERE NOT EXISTS { (:Section)-[:HAS_CHUNK]->(c) } RETURN c.id AS id",
    ),
    (
        "chunk {} has no context line",
        "MATCH (c:Chunk) WHERE c.context_line IS NULL OR trim(c.context_line) = '' RETURN c.id AS id",
    ),
    (
        "section {} has no document",
        "MATCH (s:Section) WHERE NOT EXISTS { (:Document)-[:HAS_SECTION]->(s) } RETURN s.id AS id",
    ),
    (
        "artifact {} has no page",
        "MATCH (a) WHERE (a:Table OR a:Figure OR a:Form) AND (a.page IS NULL OR a.page < 1) RETURN a.id AS id",
    ),
    (
        "artifact {} has no summary chunk",
        "MATCH (a) WHERE (a:Table OR a:Figure OR a:Form) AND NOT EXISTS { (:Chunk)-[:SUMMARIZES]->(a) } "
        "RETURN a.id AS id",
    ),
)
_EXPECTED_NEXT: Final[LiteralString] = (
    "MATCH (c:Chunk) WITH count(c) AS chunks, count(DISTINCT c.doc_id) AS docs RETURN chunks - docs AS n"
)


def _doc_from(p: dict[str, Any]) -> DocumentRecord:
    """Rebuild a document record from its node properties."""
    meta = json.loads(p["metadata_json"]) if p.get("metadata_json") else []
    return DocumentRecord(
        id=p["id"],
        key=p["key"],
        title=p["title"],
        path=p["path"],
        doc_type=p["type"],
        version=p["version"],
        sha256=p["sha256"],
        parser=p["parser"],
        valid_from=p.get("valid_from"),
        valid_to=p.get("valid_to"),
        parent_id=p.get("parent_id"),
        metadata=tuple((str(k), str(v)) for k, v in meta),
    )


def _chunk_from(p: dict[str, Any]) -> Chunk:
    """Rebuild a chunk from its node properties."""
    box = p.get("box")
    return Chunk(
        id=p["id"],
        doc_id=p["doc_id"],
        section_id="",
        text=p["text"],
        context_line=p["context_line"],
        page=int(p["page"]),
        box=(float(box[0]), float(box[1]), float(box[2]), float(box[3])) if box else None,
        order=int(p["order"]),
        kind=p["kind"],
        hidden=bool(p["hidden"]),
        quality=p.get("quality"),
        embedding_model=p.get("embedding_model") or "",
    )


def _artifact_row(a: Artifact) -> dict[str, Any]:
    """Map an artifact to its database row."""
    return {
        "id": a.id,
        "doc_id": a.doc_id,
        "section_id": a.section_id,
        "page": a.page,
        "box": list(a.box) if a.box else None,
        "summary": a.summary,
        "data_json": a.data_json,
        "chunk_id": a.chunk_id,
        "quality": a.quality,
    }


def _document_row(d: DocumentRecord) -> dict[str, Any]:
    """Map a document record to its database row."""
    return {
        "id": d.id,
        "key": d.key,
        "title": d.title,
        "path": d.path,
        "type": d.doc_type,
        "version": d.version,
        "sha256": d.sha256,
        "parser": d.parser,
        "valid_from": d.valid_from,
        "valid_to": d.valid_to,
        "parent_id": d.parent_id,
        "metadata_json": json.dumps([list(m) for m in d.metadata]),
    }


def _section_row(s: Section) -> dict[str, Any]:
    """Map a section to its database row."""
    return {
        "id": s.id,
        "doc_id": s.doc_id,
        "title": s.title,
        "level": s.level,
        "page_start": s.page_start,
        "order": s.order,
    }


def _chunk_row(c: Chunk) -> dict[str, Any]:
    """Map a chunk to its database row."""
    return {
        "id": c.id,
        "doc_id": c.doc_id,
        "section_id": c.section_id,
        "text": c.text,
        "context_line": c.context_line,
        "page": c.page,
        "box": list(c.box) if c.box else None,
        "order": c.order,
        "kind": c.kind,
        "hidden": c.hidden,
        "quality": c.quality,
        "embedding_model": c.embedding_model,
    }


class Neo4jDocStore:
    """Neo4j-backed document store."""

    def __init__(self, driver: Driver, database: str = "neo4j") -> None:
        """Create the Neo4j document store."""
        self._driver = driver
        self._db = database

    def _run(self, query: LiteralString, **params: Any) -> list[dict[str, Any]]:
        """Run one read query and return its rows as dictionaries."""
        return [dict(r) for r in self._driver.execute_query(query, params, database_=self._db).records]

    def _implicit(self, query: LiteralString, **params: Any) -> None:
        """Batched deletes (CALL IN TRANSACTIONS) need an implicit transaction, which a session provides."""
        with self._driver.session(database=self._db) as session:
            session.run(query, params).consume()

    def ensure_schema(self) -> None:
        """Nothing to create in memory."""
        for statement in SCHEMA:
            self._run(statement)
        self._run("CALL db.awaitIndexes(120)")

    def write(self, build: CorpusBuild) -> None:
        """Store everything in the build, replacing any earlier copy of the same documents."""
        ids = [d.id for d in build.documents]
        self._implicit(_DELETE_DOCS, ids=ids)
        self._run(_DELETE_DOC_NODES, ids=ids)
        self._run(_WRITE_DOCS, rows=[_document_row(d) for d in build.documents])
        self._run(_WRITE_SECTIONS, rows=[_section_row(sec) for sec in build.sections])
        self._run(_WRITE_CHUNKS, rows=[_chunk_row(c) for c in build.chunks])
        ordered = sorted(build.chunks, key=lambda c: (c.doc_id, c.order))
        pairs = [{"a": a.id, "b": b.id} for a, b in itertools.pairwise(ordered) if a.doc_id == b.doc_id]
        self._run(_WRITE_NEXT, pairs=pairs)
        for query, kind in ((_WRITE_TABLES, "Table"), (_WRITE_FIGURES, "Figure"), (_WRITE_FORMS, "Form")):
            self._run(query, rows=[_artifact_row(a) for a in build.artifacts if a.kind == kind])

    def documents(self, as_of: str | None = None) -> list[DocumentRecord]:
        """Document versions, or only those valid on ``as_of`` (an ISO date)."""
        return [_doc_from(r["p"]) for r in self._run(_DOCUMENTS, day=as_of)]

    def chunks(self, doc_id: str) -> list[Chunk]:
        """Chunks of one document in reading order."""
        return [_chunk_from(r["p"]) for r in self._run(_CHUNKS, id=doc_id)]

    def sections(self, doc_id: str) -> list[Section]:
        """Sections of one document in reading order."""
        return [
            Section(
                id=r["p"]["id"],
                doc_id=r["p"]["doc_id"],
                title=r["p"]["title"],
                level=int(r["p"]["level"]),
                page_start=int(r["p"]["page_start"]),
                order=int(r["p"]["order"]),
            )
            for r in self._run(_SECTIONS, id=doc_id)
        ]

    def artifacts(self, doc_id: str) -> list[Artifact]:
        """Tables, figures and forms of one document, kept whole (the data behind a summary chunk)."""
        out = []
        for r in self._run(_ARTIFACTS, id=doc_id):
            p = r["p"]
            box = p.get("box")
            out.append(
                Artifact(
                    id=p["id"],
                    kind=r["kind"],
                    doc_id=p["doc_id"],
                    section_id=r["section_id"] or "",
                    page=int(p["page"]),
                    box=(float(box[0]), float(box[1]), float(box[2]), float(box[3])) if box else None,
                    summary=p["summary"],
                    data=json.loads(p["data_json"]),
                    chunk_id=r["chunk_id"] or "",
                    quality=p.get("quality"),
                )
            )
        return out

    def delete_document(self, doc_id: str) -> None:
        """Remove one document with its sections, chunks, tables, figures and forms."""
        self._implicit(_DELETE_DOCS, ids=[doc_id])
        self._run(_DELETE_DOC_NODES, ids=[doc_id])

    def set_acl(self, doc_id: str, acl: Sequence[str]) -> None:
        """Replace one document's access rules, keeping the rest of its metadata."""
        rows = self._run(_DOC_METADATA, id=doc_id)
        if not rows:
            raise KeyError(doc_id)
        meta = json.loads(rows[0]["m"]) if rows[0]["m"] else []
        kept = [m for m in meta if m and m[0] != "acl"]
        self._run(_SET_DOC_METADATA, id=doc_id, m=json.dumps([*(["acl", a] for a in acl), *kept]))

    def mark_embedded(self, model: str, chunk_ids: Sequence[str]) -> None:
        """Record which embedding model produced the vectors of these chunks."""
        self._run(_MARK_EMBEDDED, ids=list(chunk_ids), model=model)

    def counts(self) -> dict[str, int]:
        """Return the node and relationship counts by kind."""
        return {label: int(self._run(query)[0]["n"]) for label, query in _COUNTS}

    def next_links(self) -> int:
        """How many NEXT links exist (one fewer than the chunks, per document)."""
        return int(self._run(_NEXT_COUNT)[0]["n"])

    def problems(self) -> list[str]:
        """Integrity problems. A chunk without a page or a section, a section without a document, and so on."""
        found: list[str] = []
        for template, query in _PROBLEMS:
            found.extend(template.format(r["id"]) for r in self._run(query))
        expected = int(self._run(_EXPECTED_NEXT)[0]["n"])
        links = self.next_links()
        if links != expected:
            found.append(f"expected {expected} NEXT links in reading order, found {links}")
        return found

    def reset_all(self) -> None:
        """Delete everything this store holds, so the next run starts clean."""
        self._implicit(_RESET)
        for statement in DROPS:
            self._run(statement)
