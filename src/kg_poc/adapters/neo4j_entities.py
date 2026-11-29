"""Neo4j entity graph: Entity, Mention, SAME_AS, fact relationships, REFERS_TO, and the review queue and decisions.

Every write is a MERGE on an id. ``write`` replaces the whole entity graph, so rebuilding never duplicates.
Relationship types cannot be parameters in Cypher, so each fact type has its own fixed statement.
"""

from __future__ import annotations

import json
from typing import Any, Final, LiteralString

from neo4j import Driver

from kg_poc.docint.graph.model import (
    Decision,
    Dropped,
    Entity,
    Fact,
    GraphBuild,
    Mention,
    RefLink,
    ReviewPair,
    SameAs,
)
from kg_poc.docint.graph.resolution.names import clean_name

SCHEMA: Final[tuple[LiteralString, ...]] = (
    "CREATE CONSTRAINT entity_id IF NOT EXISTS FOR (n:Entity) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT mention_id IF NOT EXISTS FOR (n:Mention) REQUIRE n.id IS UNIQUE",
    "CREATE INDEX mention_chunk IF NOT EXISTS FOR (n:Mention) ON (n.chunk_id)",
    "CREATE FULLTEXT INDEX entity_names IF NOT EXISTS FOR (n:Entity) ON EACH [n.name, n.aliases]",
)
DROPS: Final[tuple[LiteralString, ...]] = (
    "DROP CONSTRAINT entity_id IF EXISTS",
    "DROP CONSTRAINT mention_id IF EXISTS",
    "DROP INDEX mention_chunk IF EXISTS",
    "DROP INDEX entity_names IF EXISTS",
)
FACT_TYPES: Final = ("PARTY_TO", "SUPPLIES", "HAS_CLAUSE", "HAS_OBLIGATION", "GOVERNED_BY", "RELATED_TO")

_CLEAR: Final[LiteralString] = (
    "MATCH (n) WHERE n:Entity OR n:Mention OR n:ReviewPair OR n:Decision OR n:GraphRun OR n:Community "
    "CALL (n) { DETACH DELETE n } IN TRANSACTIONS OF 1000 ROWS"
)
_CLEAR_REFS: Final[LiteralString] = "MATCH (:Chunk)-[r:REFERS_TO]->(:Section) DELETE r"
_WRITE_ENTITIES: Final[LiteralString] = (
    "UNWIND $rows AS r MERGE (e:Entity {id: r.id}) "
    "SET e.name = r.name, e.type = r.type, e.aliases = r.aliases, e.confidence = r.confidence, "
    "e.mention_count = r.mention_count, e.low_confidence = r.low_confidence, e.ids_json = r.ids_json, "
    "e.merged_into = r.merged_into, e.clean_names = r.clean_names"
)
_WRITE_MENTIONS: Final[LiteralString] = (
    "UNWIND $rows AS r MERGE (m:Mention {id: r.id}) "
    "SET m.chunk_id = r.chunk_id, m.doc_id = r.doc_id, m.name = r.name, m.type = r.type, m.confidence = r.confidence, "
    "m.sentence = r.sentence, m.run_id = r.run_id, m.extractor = r.extractor, m.low_confidence = r.low_confidence, "
    "m.ids_json = r.ids_json, m.entity_id = r.entity_id "
    "WITH m, r MATCH (e:Entity {id: r.entity_id}) MERGE (m)-[:RESOLVES_TO]->(e) "
    "WITH m, r MATCH (c:Chunk {id: r.chunk_id}) MERGE (c)-[:HAS_MENTION]->(m)"
)
_WRITE_SAME_AS: Final[LiteralString] = (
    "UNWIND $rows AS r MATCH (a:Entity {id: r.source_id}), (b:Entity {id: r.target_id}) "
    "MERGE (a)-[l:SAME_AS {id: r.id}]->(b) "
    "SET l.layer = r.layer, l.method = r.method, l.confidence = r.confidence, l.decided_by = r.decided_by, "
    "l.status = r.status"
)
_FACT_TAIL: Final[LiteralString] = (
    "SET f.related_kind = r.related_kind, f.type = r.related_kind, f.confidence = r.confidence, "
    "f.sentence = r.sentence, f.chunk_id = r.chunk_id, f.doc_id = r.doc_id, f.run_id = r.run_id, "
    "f.low_confidence = r.low_confidence"
)
_HEAD: Final[LiteralString] = "UNWIND $rows AS r MATCH (a:Entity {id: r.source_id}), (b:Entity {id: r.target_id}) "
_WRITE_FACTS: Final[dict[str, LiteralString]] = {
    "PARTY_TO": _HEAD + "MERGE (a)-[f:PARTY_TO {id: r.id}]->(b) " + _FACT_TAIL,
    "SUPPLIES": _HEAD + "MERGE (a)-[f:SUPPLIES {id: r.id}]->(b) " + _FACT_TAIL,
    "HAS_CLAUSE": _HEAD + "MERGE (a)-[f:HAS_CLAUSE {id: r.id}]->(b) " + _FACT_TAIL,
    "HAS_OBLIGATION": _HEAD + "MERGE (a)-[f:HAS_OBLIGATION {id: r.id}]->(b) " + _FACT_TAIL,
    "GOVERNED_BY": _HEAD + "MERGE (a)-[f:GOVERNED_BY {id: r.id}]->(b) " + _FACT_TAIL,
    "RELATED_TO": _HEAD + "MERGE (a)-[f:RELATED_TO {id: r.id}]->(b) " + _FACT_TAIL,
}
_WRITE_REFS: Final[LiteralString] = (
    "UNWIND $rows AS r MATCH (c:Chunk {id: r.chunk_id}), (s:Section {id: r.section_id}) "
    "MERGE (c)-[:REFERS_TO {text: r.text}]->(s)"
)
_WRITE_REVIEW: Final[LiteralString] = (
    "UNWIND $rows AS r MERGE (p:ReviewPair {id: r.id}) "
    "SET p.a_id = r.a_id, p.b_id = r.b_id, p.reason = r.reason, p.score = r.score, p.status = r.status"
)
_WRITE_DECISIONS: Final[LiteralString] = (
    "UNWIND $rows AS r MERGE (d:Decision {id: r.id}) SET d.a_id = r.a_id, d.b_id = r.b_id, d.verdict = r.verdict"
)
_WRITE_RUN: Final[LiteralString] = (
    "MERGE (g:GraphRun {id: $id}) SET g.extractor = $extractor, g.cache_hits = $cache_hits, "
    "g.dropped_json = $dropped_json, g.unresolved_json = $unresolved_json"
)
_COUNTS: Final[tuple[tuple[str, LiteralString], ...]] = (
    ("Entity", "MATCH (n:Entity) RETURN count(n) AS n"),
    ("Canonical", "MATCH (n:Entity) WHERE n.merged_into = '' RETURN count(n) AS n"),
    ("Mention", "MATCH (n:Mention) RETURN count(n) AS n"),
    ("SAME_AS", "MATCH (:Entity)-[r:SAME_AS {status: 'active'}]->(:Entity) RETURN count(r) AS n"),
    (
        "Fact",
        "MATCH (:Entity)-[r]->(:Entity) WHERE type(r) IN $types RETURN count(r) AS n",
    ),
    ("REFERS_TO", "MATCH (:Chunk)-[r:REFERS_TO]->(:Section) RETURN count(r) AS n"),
    ("Review", "MATCH (p:ReviewPair {status: 'open'}) RETURN count(p) AS n"),
)
_FIND: Final[LiteralString] = (
    "MATCH (e:Entity) WHERE any(n IN e.clean_names WHERE n CONTAINS $text) RETURN properties(e) AS p ORDER BY e.id"
)


def _ids(raw: str | None) -> tuple[tuple[str, str], ...]:
    return tuple((str(k), str(v)) for k, v in json.loads(raw)) if raw else ()


def _entity(p: dict[str, Any]) -> Entity:
    return Entity(
        id=p["id"],
        name=p["name"],
        label=p["type"],
        aliases=tuple(p.get("aliases") or ()),
        confidence=float(p["confidence"]),
        mention_count=int(p["mention_count"]),
        low_confidence=bool(p["low_confidence"]),
        ids=_ids(p.get("ids_json")),
        merged_into=p.get("merged_into") or "",
    )


def _mention(p: dict[str, Any]) -> Mention:
    return Mention(
        id=p["id"],
        chunk_id=p["chunk_id"],
        doc_id=p["doc_id"],
        name=p["name"],
        label=p["type"],
        confidence=float(p["confidence"]),
        sentence=p["sentence"],
        run_id=p["run_id"],
        extractor=p["extractor"],
        low_confidence=bool(p["low_confidence"]),
        ids=_ids(p.get("ids_json")),
        entity_id=p["entity_id"],
    )


class Neo4jEntityStore:
    def __init__(self, driver: Driver, database: str = "neo4j") -> None:
        self._driver = driver
        self._db = database

    def _run(self, query: LiteralString, **params: Any) -> list[dict[str, Any]]:
        return [dict(r) for r in self._driver.execute_query(query, params, database_=self._db).records]

    def _implicit(self, query: LiteralString) -> None:
        with self._driver.session(database=self._db) as session:
            session.run(query).consume()

    def ensure_schema(self) -> None:
        for statement in SCHEMA:
            self._run(statement)
        self._run("CALL db.awaitIndexes(120)")

    def write(self, build: GraphBuild) -> None:
        self._implicit(_CLEAR)
        self._run(_CLEAR_REFS)
        self._run(
            _WRITE_ENTITIES,
            rows=[
                {
                    "id": e.id,
                    "name": e.name,
                    "type": e.label,
                    "aliases": list(e.aliases),
                    "confidence": e.confidence,
                    "mention_count": e.mention_count,
                    "low_confidence": e.low_confidence,
                    "ids_json": json.dumps([list(i) for i in e.ids]),
                    "merged_into": e.merged_into,
                    "clean_names": [clean_name(n) for n in (e.name, *e.aliases)],
                }
                for e in build.entities
            ],
        )
        self._run(
            _WRITE_MENTIONS,
            rows=[
                {
                    "id": m.id,
                    "chunk_id": m.chunk_id,
                    "doc_id": m.doc_id,
                    "name": m.name,
                    "type": m.label,
                    "confidence": m.confidence,
                    "sentence": m.sentence,
                    "run_id": m.run_id,
                    "extractor": m.extractor,
                    "low_confidence": m.low_confidence,
                    "ids_json": json.dumps([list(i) for i in m.ids]),
                    "entity_id": m.entity_id,
                }
                for m in build.mentions
            ],
        )
        self._run(
            _WRITE_SAME_AS,
            rows=[
                {
                    "id": s.id,
                    "source_id": s.source_id,
                    "target_id": s.target_id,
                    "layer": s.layer,
                    "method": s.method,
                    "confidence": s.confidence,
                    "decided_by": s.decided_by,
                    "status": s.status,
                }
                for s in build.same_as
            ],
        )
        for kind, query in _WRITE_FACTS.items():
            self._run(
                query,
                rows=[
                    {
                        "id": f.id,
                        "source_id": f.source_id,
                        "target_id": f.target_id,
                        "related_kind": f.related_kind,
                        "confidence": f.confidence,
                        "sentence": f.sentence,
                        "chunk_id": f.chunk_id,
                        "doc_id": f.doc_id,
                        "run_id": f.run_id,
                        "low_confidence": f.low_confidence,
                    }
                    for f in build.facts
                    if f.type == kind
                ],
            )
        self._run(
            _WRITE_REFS,
            rows=[{"chunk_id": r.chunk_id, "section_id": r.section_id, "text": r.text} for r in build.refs],
        )
        self._run(
            _WRITE_REVIEW,
            rows=[
                {"id": r.id, "a_id": r.a_id, "b_id": r.b_id, "reason": r.reason, "score": r.score, "status": r.status}
                for r in build.review
            ],
        )
        self._run(
            _WRITE_DECISIONS,
            rows=[
                {"id": f"{d.a_id}~{d.b_id}", "a_id": d.a_id, "b_id": d.b_id, "verdict": d.verdict}
                for d in build.decisions
            ],
        )
        self._run(
            _WRITE_RUN,
            id=build.run_id,
            extractor=build.extractor,
            cache_hits=build.cache_hits,
            dropped_json=json.dumps([[d.what, d.reason, d.chunk_id] for d in build.dropped]),
            unresolved_json=json.dumps(list(build.unresolved)),
        )

    def load(self) -> GraphBuild:
        run = self._run("MATCH (g:GraphRun) RETURN properties(g) AS p LIMIT 1")
        info = run[0]["p"] if run else {}
        facts = self._run(
            "MATCH (a:Entity)-[r]->(b:Entity) WHERE type(r) IN $types "
            "RETURN a.id AS s, b.id AS t, type(r) AS ty, properties(r) AS p ORDER BY r.id",
            types=list(FACT_TYPES),
        )
        links = self._run(
            "MATCH (a:Entity)-[r:SAME_AS]->(b:Entity) RETURN a.id AS s, b.id AS t, properties(r) AS p ORDER BY r.id"
        )
        refs = self._run(
            "MATCH (c:Chunk)-[r:REFERS_TO]->(s:Section) "
            "RETURN c.id AS cid, s.id AS sid, r.text AS text ORDER BY cid, sid, text"
        )
        return GraphBuild(
            run_id=info.get("id", ""),
            mentions=tuple(
                _mention(r["p"]) for r in self._run("MATCH (m:Mention) RETURN properties(m) AS p ORDER BY m.id")
            ),
            entities=tuple(
                _entity(r["p"]) for r in self._run("MATCH (e:Entity) RETURN properties(e) AS p ORDER BY e.id")
            ),
            same_as=tuple(
                SameAs(
                    r["p"]["id"],
                    r["s"],
                    r["t"],
                    int(r["p"]["layer"]),
                    r["p"]["method"],
                    float(r["p"]["confidence"]),
                    r["p"]["decided_by"],
                    r["p"]["status"],
                )
                for r in links
            ),
            review=tuple(
                ReviewPair(
                    r["p"]["id"],
                    r["p"]["a_id"],
                    r["p"]["b_id"],
                    r["p"]["reason"],
                    float(r["p"]["score"]),
                    r["p"]["status"],
                )
                for r in self._run("MATCH (p:ReviewPair) RETURN properties(p) AS p ORDER BY p.id")
            ),
            decisions=tuple(
                Decision(r["p"]["a_id"], r["p"]["b_id"], r["p"]["verdict"])
                for r in self._run("MATCH (d:Decision) RETURN properties(d) AS p ORDER BY d.id")
            ),
            facts=tuple(
                Fact(
                    id=r["p"]["id"],
                    source_id=r["s"],
                    target_id=r["t"],
                    type=r["ty"],
                    related_kind=r["p"].get("related_kind") or "",
                    confidence=float(r["p"]["confidence"]),
                    sentence=r["p"]["sentence"],
                    chunk_id=r["p"]["chunk_id"],
                    doc_id=r["p"]["doc_id"],
                    run_id=r["p"]["run_id"],
                    low_confidence=bool(r["p"]["low_confidence"]),
                )
                for r in facts
            ),
            refs=tuple(RefLink(r["cid"], r["sid"], r["text"]) for r in refs),
            dropped=tuple(Dropped(w, why, c) for w, why, c in json.loads(info.get("dropped_json") or "[]")),
            unresolved=tuple(json.loads(info.get("unresolved_json") or "[]")),
            extractor=info.get("extractor", ""),
            cache_hits=int(info.get("cache_hits") or 0),
        )

    def counts(self) -> dict[str, int]:
        return {label: int(self._run(query, types=list(FACT_TYPES))[0]["n"]) for label, query in _COUNTS}

    def find(self, text: str) -> list[Entity]:
        wanted = clean_name(text)
        return [_entity(r["p"]) for r in self._run(_FIND, text=wanted)] if wanted else []

    def reset_all(self) -> None:
        self._implicit(_CLEAR)
        self._run(_CLEAR_REFS)
        for statement in DROPS:
            self._run(statement)
