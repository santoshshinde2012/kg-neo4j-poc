"""Neo4j search over Chunk nodes: the vector index ``chunk_vec`` and the full-text index ``chunk_text``.

Both are queried with the Cypher 25 SEARCH clause. The vector search filters inside the index (by document); the
full-text search has no inner filter, so a generous top-k is filtered afterwards.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace
from typing import Any, Final, LiteralString

from neo4j import Driver

from kg_poc.adapters.neo4j_docint import _chunk_from
from kg_poc.config import ConfigError
from kg_poc.docint.model import Chunk
from kg_poc.docint.search.model import Hit, SearchFilter

TEXT_TOP_K: Final = 10_000
VECTOR_TOP_K: Final = 200
STORE_BATCH: Final = 1_000  # vectors per write transaction: bounded memory per transaction on a large corpus
_CREATE: Final = (
    "CREATE VECTOR INDEX chunk_vec IF NOT EXISTS FOR (c:Chunk) ON (c.embedding) WITH [c.doc_id] "
    "OPTIONS {indexConfig: {`vector.dimensions`: %d, `vector.similarity_function`: 'cosine'}}"
)
_SHOW: Final[LiteralString] = "SHOW INDEXES YIELD name, options WHERE name = 'chunk_vec' RETURN options"
_STORE: Final[LiteralString] = "UNWIND $rows AS r MATCH (c:Chunk {id: r.id}) SET c.embedding = r.vector"
_VECTOR: Final[LiteralString] = (
    "CYPHER 25 MATCH (c:Chunk) SEARCH c IN (VECTOR INDEX chunk_vec FOR $vec LIMIT $top_k) SCORE AS score "
    "RETURN properties(c) AS p, score ORDER BY score DESC, c.id LIMIT $limit"
)
_VECTOR_IN_DOCS: Final[LiteralString] = (
    "CYPHER 25 MATCH (c:Chunk) SEARCH c IN (VECTOR INDEX chunk_vec FOR $vec WHERE c.doc_id IN $docs LIMIT $top_k) "
    "SCORE AS score RETURN properties(c) AS p, score ORDER BY score DESC, c.id LIMIT $limit"
)
_TEXT: Final[LiteralString] = (
    "CYPHER 25 MATCH (c:Chunk) SEARCH c IN (FULLTEXT INDEX chunk_text FOR $q LIMIT $top_k) SCORE AS score "
    "WHERE ($docs IS NULL OR c.doc_id IN $docs) AND ($hidden OR c.hidden = false) "
    "RETURN properties(c) AS p, score ORDER BY score DESC, c.id LIMIT $limit"
)
_SECTIONS: Final[LiteralString] = (
    "MATCH (s:Section)-[:HAS_CHUNK]->(c:Chunk) WHERE c.id IN $ids RETURN c.id AS id, s.id AS sid"
)
_CLEAR: Final[LiteralString] = "MATCH (c:Chunk) REMOVE c.embedding, c.embedding_model"
_LUCENE_SPECIAL = set('+-&|!(){}[]^"~*?:\\/')


def _escape(query: str) -> str:
    """Words from a question, without Lucene syntax characters (a stray colon or quote must not be a syntax error)."""
    return " ".join("".join(ch if ch not in _LUCENE_SPECIAL else " " for ch in query).split())


class Neo4jChunkSearcher:
    """Neo4j-backed chunk searcher."""

    def __init__(self, driver: Driver, database: str = "neo4j") -> None:
        """Create the Neo4j chunk searcher."""
        self._driver = driver
        self._db = database

    def _run(self, query: LiteralString, **params: Any) -> list[dict[str, Any]]:
        """Run one read query and return its rows as dictionaries."""
        return [dict(r) for r in self._driver.execute_query(query, params, database_=self._db).records]

    def ensure_index(self, dimensions: int) -> None:
        """Create the vector index for this many dimensions, or drop and create it again when they changed.

        Neo4j has no way to alter a vector index's dimensions, so a new embedding model means a new index; the
        indexer then writes every chunk's vector again.
        """
        existing = self._run(_SHOW)
        if existing:
            have = existing[0]["options"]["indexConfig"].get("vector.dimensions")
            if have == dimensions:
                return
            self._run("DROP INDEX chunk_vec IF EXISTS")
        self._run(_CREATE % int(dimensions))
        self._run("CALL db.awaitIndexes(120)")

    def store(self, vectors: Mapping[str, tuple[float, ...]]) -> None:
        """Store the embedding vectors on the chunk nodes, ``STORE_BATCH`` rows per transaction.

        Each batch is its own transaction, so one write never holds every vector of the corpus in memory. A failed
        batch leaves earlier ones written; ``docs index`` embeds and writes every chunk again, so a rerun repairs it.
        """
        rows = [{"id": cid, "vector": list(vec)} for cid, vec in vectors.items()]
        for start in range(0, len(rows), STORE_BATCH):
            self._run(_STORE, rows=rows[start : start + STORE_BATCH])

    def _hits(self, rows: list[dict[str, Any]]) -> list[Hit]:
        """Turn query rows into search hits."""
        if not rows:
            return []
        sections = {r["id"]: r["sid"] for r in self._run(_SECTIONS, ids=[r["p"]["id"] for r in rows])}
        out = []
        for r in rows:
            chunk = _chunk_from(r["p"])
            out.append(Hit(_with_section(chunk, sections.get(chunk.id, "")), round(float(r["score"]), 6)))
        return out

    def vector_hits(self, vector: tuple[float, ...], limit: int, flt: SearchFilter) -> list[Hit]:
        """Return the chunks nearest to the vector, honoring the filter."""
        existing = self._run(_SHOW)
        if not existing:
            return []
        have = existing[0]["options"]["indexConfig"].get("vector.dimensions")
        if have != len(vector):
            raise ConfigError(
                f"the vector index holds {have}-number vectors but the embedding model gives {len(vector)}; "
                "the chunks were embedded with another model. Run ./run.sh docs index to embed them again"
            )
        if flt.doc_ids is None:
            rows = self._run(_VECTOR, vec=list(vector), top_k=max(VECTOR_TOP_K, limit), limit=limit)
        else:
            rows = self._run(
                _VECTOR_IN_DOCS, vec=list(vector), docs=sorted(flt.doc_ids), top_k=max(VECTOR_TOP_K, limit), limit=limit
            )
        return self._hits(rows)

    def text_hits(self, query: str, limit: int, flt: SearchFilter) -> list[Hit]:
        """Return the chunks that best match the words, honoring the filter."""
        escaped = _escape(query)
        if not escaped:
            return []
        rows = self._run(
            _TEXT,
            q=escaped,
            docs=sorted(flt.doc_ids) if flt.doc_ids is not None else None,
            hidden=flt.include_hidden,
            top_k=TEXT_TOP_K,
            limit=limit,
        )
        return self._hits(rows)

    def reset_all(self) -> None:
        """Delete everything this store holds, so the next run starts clean."""
        self._run(_CLEAR)
        self._run("DROP INDEX chunk_vec IF EXISTS")


def _with_section(chunk: Chunk, section_id: str) -> Chunk:
    """Return the chunk with its section id filled in."""
    return replace(chunk, section_id=section_id) if section_id else chunk
