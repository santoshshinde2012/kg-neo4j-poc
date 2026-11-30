"""Passage store on a Neo4j full-text (Lucene) index, filtered by release and document version in the same query.

It shares the Neo4j server with the graph for convenience only. It is a separate artifact with its own completion
marker and is reached only through the passage ports, so it can be swapped for a file or hosted index.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, Final, LiteralString

from neo4j import Driver, ManagedTransaction

from kg_poc.domain.model import EvidenceRef, Passage
from kg_poc.ports import ScoredPassage
from kg_poc.retrieval.scoring import tokens

SCHEMA: Final[tuple[LiteralString, ...]] = (
    "CREATE CONSTRAINT passage_key IF NOT EXISTS FOR (n:Passage) REQUIRE (n.release_id, n.passage_id) IS UNIQUE",
    "CREATE CONSTRAINT passage_artifact_key IF NOT EXISTS FOR (n:PassageArtifact) REQUIRE n.release_id IS UNIQUE",
    "CREATE INDEX passage_scope IF NOT EXISTS FOR (n:Passage) ON (n.release_id, n.doc_version_id)",
    "CREATE FULLTEXT INDEX passage_text IF NOT EXISTS FOR (n:Passage) ON EACH [n.text]",
)

_WRITE: Final = (
    "UNWIND $rows AS r MERGE (p:Passage {release_id: $rel, passage_id: r.passage_id}) "
    "SET p.text = r.text, p.kind = r.kind, p.doc_version_id = r.doc_version_id, p.sha256 = r.sha256, "
    "p.page = r.page, p.section = r.section, p.row = r.row"
)
_MARK: Final = "MERGE (a:PassageArtifact {release_id: $rel}) SET a.passages = $count"
_HAS: Final = "MATCH (a:PassageArtifact {release_id: $rel}) RETURN count(a) > 0 AS ok"
_DELETE: Final = (
    "MATCH (n) WHERE n.release_id = $rel AND (n:Passage OR n:PassageArtifact) "
    "CALL (n) { DETACH DELETE n } IN TRANSACTIONS OF 1000 ROWS"
)
_RESET: Final = (
    "MATCH (n) WHERE n:Passage OR n:PassageArtifact CALL (n) { DETACH DELETE n } IN TRANSACTIONS OF 1000 ROWS"
)
# Cypher 25 SEARCH clause (full-text since Neo4j 2026.09; the procedure form is deprecated). Full-text SEARCH has no
# inner WHERE, so the release and document-version filter post-filters a generous top-k. See docs/reference.md "Limits".
SEARCH_TOP_K: Final = 10_000
_SEARCH: Final = (
    "CYPHER 25 "
    "MATCH (p:Passage) SEARCH p IN (FULLTEXT INDEX passage_text FOR $q LIMIT $top_k) SCORE AS score "
    "WHERE p.release_id = $rel AND ($docs IS NULL OR p.doc_version_id IN $docs) "
    "RETURN properties(p) AS p, score ORDER BY score DESC, p.passage_id LIMIT $limit"
)


def lucene_query(text: str) -> str:
    """Only plain alphanumeric terms reach Lucene, so user text cannot inject query syntax."""
    terms = sorted({t for t in tokens(text) if t.replace(".", "").isalnum()})
    return " OR ".join(f'"{t}"' for t in terms)


def _passage(p: dict[str, Any]) -> Passage:
    """Rebuild a passage from its node properties."""
    row = p.get("row")
    return Passage(
        passage_id=str(p["passage_id"]),
        text=str(p["text"]),
        kind=str(p["kind"]),
        evidence=EvidenceRef(
            str(p["doc_version_id"]),
            str(p["sha256"]),
            int(p["page"]),
            str(p["section"]),
            int(row) if row is not None else None,
        ),
    )


class Neo4jPassageStore:
    """Neo4j-backed passage store."""

    def __init__(self, driver: Driver, database: str = "neo4j") -> None:
        """Create the Neo4j passage store."""
        self._driver = driver
        self._db = database

    def ensure_schema(self) -> None:
        """Nothing to create in memory."""
        for statement in SCHEMA:
            self._driver.execute_query(statement, database_=self._db)
        self._driver.execute_query("CALL db.awaitIndexes(120)", database_=self._db)

    def write(self, release_id: str, passages: Sequence[Passage]) -> None:
        """Store the passages for one release."""
        rows = [
            {
                "passage_id": p.passage_id,
                "text": p.text,
                "kind": p.kind,
                "doc_version_id": p.evidence.doc_version_id,
                "sha256": p.evidence.sha256,
                "page": p.evidence.page,
                "section": p.evidence.section,
                "row": p.evidence.row,
            }
            for p in passages
        ]
        with self._driver.session(database=self._db) as session:
            session.execute_write(self._write_tx, release_id, rows)

    @staticmethod
    def _write_tx(tx: ManagedTransaction, rel: str, rows: list[dict[str, Any]]) -> None:
        """Write the passage rows inside one transaction."""
        tx.run(_WRITE, rel=rel, rows=rows).consume()
        tx.run(_MARK, rel=rel, count=len(rows)).consume()

    def delete_release(self, release_id: str) -> None:
        """Delete everything stored for one release."""
        with self._driver.session(database=self._db) as session:
            session.run(_DELETE, rel=release_id).consume()

    def reset_all(self) -> None:
        """Delete everything this store holds, so the next run starts clean."""
        with self._driver.session(database=self._db) as session:
            session.run(_RESET).consume()

    def has_release(self, release_id: str) -> bool:
        """Return whether anything is stored for the release."""
        return bool(self._driver.execute_query(_HAS, rel=release_id, database_=self._db).records[0]["ok"])

    def search(
        self, release_id: str, query: str, doc_version_ids: Sequence[str] | None, limit: int
    ) -> list[ScoredPassage]:
        """Return the best matching passages of a release for the query."""
        q = lucene_query(query)
        if not q:
            return []
        records = self._driver.execute_query(
            _SEARCH,
            q=q,
            rel=release_id,
            docs=list(doc_version_ids) if doc_version_ids is not None else None,
            limit=limit,
            top_k=SEARCH_TOP_K,
            database_=self._db,
        ).records
        return [ScoredPassage(_passage(dict(r["p"])), round(float(r["score"]), 6)) for r in records]
