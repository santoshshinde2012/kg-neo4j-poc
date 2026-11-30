"""Release registry in Neo4j: immutable manifests, one active pointer switched in a single transaction, events."""

from __future__ import annotations

import json
from typing import Any, Final, LiteralString

from neo4j import Driver, ManagedTransaction

from kg_poc.adapters.memory_release import UnknownReleaseError
from kg_poc.domain.release import ReleaseEvent, ReleaseManifest, ReleaseRecord, ReleaseStatus
from kg_poc.ports import Clock

SCHEMA: Final[tuple[LiteralString, ...]] = (
    "CREATE CONSTRAINT release_id IF NOT EXISTS FOR (n:Release) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT pointer_name IF NOT EXISTS FOR (n:ActivePointer) REQUIRE n.name IS UNIQUE",
    "CREATE CONSTRAINT release_event_seq IF NOT EXISTS FOR (n:ReleaseEvent) REQUIRE n.seq IS UNIQUE",
)

_RESET: Final = "MATCH (n) WHERE n:Release OR n:ActivePointer OR n:ReleaseEvent DETACH DELETE n"
_COUNT: Final = "MATCH (r:Release) RETURN count(r) AS n"
_REGISTER: Final = (
    "CREATE (r:Release {id: $id, status: 'candidate', created_at: $created_at, schema_version: $schema_version, "
    "dataset: $dataset, graph_artifact: $graph_artifact, passage_artifact: $passage_artifact, "
    "documents_json: $documents_json, counts_json: $counts_json})"
)
_SET_STATUS: Final = "MATCH (r:Release {id: $id}) SET r.status = $status RETURN r.id AS id"
_ACTIVATE: Final = (
    "MATCH (new:Release {id: $id}) "
    "MERGE (p:ActivePointer {name: 'active'}) "
    "WITH new, p, p.release_id AS old "
    "OPTIONAL MATCH (o:Release {id: old}) "
    "FOREACH (_ IN CASE WHEN o IS NOT NULL AND o.id <> $id THEN [1] ELSE [] END | "
    "  SET o.status = 'retired', p.previous_release_id = o.id) "
    "SET new.status = 'active', p.release_id = $id, p.switched_at = $at "
    "RETURN old"
)
_ACTIVE: Final = (
    "MATCH (p:ActivePointer {name: 'active'}) MATCH (r:Release {id: p.release_id}) RETURN properties(r) AS r"
)
_PREVIOUS: Final = "MATCH (p:ActivePointer {name: 'active'}) RETURN p.previous_release_id AS prev"
_GET: Final = "MATCH (r:Release {id: $id}) RETURN properties(r) AS r"
_LIST: Final = "MATCH (r:Release) RETURN properties(r) AS r ORDER BY r.id"
_EVENT: Final = (
    "OPTIONAL MATCH (e:ReleaseEvent) WITH coalesce(max(e.seq), 0) AS n "
    "CREATE (:ReleaseEvent {seq: n + 1, at: $at, action: $action, release_id: $id, detail: $detail})"
)
_HISTORY: Final = "MATCH (e:ReleaseEvent) RETURN properties(e) AS e ORDER BY e.seq"


def _record(p: dict[str, Any]) -> ReleaseRecord:
    """Rebuild a release record from its node properties."""
    manifest = ReleaseManifest(
        release_id=str(p["id"]),
        created_at=str(p["created_at"]),
        schema_version=str(p["schema_version"]),
        dataset=str(p["dataset"]),
        graph_artifact=str(p["graph_artifact"]),
        passage_artifact=str(p["passage_artifact"]),
        documents=json.loads(p["documents_json"]),
        counts=json.loads(p["counts_json"]),
    )
    return ReleaseRecord(manifest, ReleaseStatus(str(p["status"])))


class Neo4jReleaseRegistry:
    """Neo4j-backed release registry."""

    def __init__(self, driver: Driver, clock: Clock, database: str = "neo4j") -> None:
        """Create the Neo4j release registry."""
        self._driver = driver
        self._clock = clock
        self._db = database

    def _q(self, query: LiteralString, **params: Any) -> list[dict[str, Any]]:
        """Run one read query and return its rows as dictionaries."""
        return [dict(r) for r in self._driver.execute_query(query, params, database_=self._db).records]

    def ensure_schema(self) -> None:
        """Nothing to create in memory."""
        for statement in SCHEMA:
            self._q(statement)

    def reset_all(self) -> None:
        """Delete everything this store holds, so the next run starts clean."""
        self._q(_RESET)

    def next_release_id(self) -> str:
        """Return the next unused release id."""
        return f"R{int(self._q(_COUNT)[0]['n']) + 1:04d}"

    def register(self, m: ReleaseManifest) -> None:
        """Record a new release and its manifest in one transaction."""
        with self._driver.session(database=self._db) as s:
            s.execute_write(self._register_tx, m, self._clock.now_iso())

    @staticmethod
    def _register_tx(tx: ManagedTransaction, m: ReleaseManifest, at: str) -> None:
        """Create the release node and its first event inside one transaction."""
        tx.run(
            _REGISTER,
            id=m.release_id,
            created_at=m.created_at,
            schema_version=m.schema_version,
            dataset=m.dataset,
            graph_artifact=m.graph_artifact,
            passage_artifact=m.passage_artifact,
            documents_json=json.dumps(m.documents, sort_keys=True),
            counts_json=json.dumps(m.counts, sort_keys=True),
        ).consume()
        tx.run(_EVENT, at=at, action="registered", id=m.release_id, detail=m.dataset).consume()

    def set_status(self, release_id: str, status: ReleaseStatus, detail: str = "") -> None:
        """Change a release's status and record why."""
        with self._driver.session(database=self._db) as s:
            s.execute_write(self._status_tx, release_id, status, detail, self._clock.now_iso())

    @staticmethod
    def _status_tx(tx: ManagedTransaction, release_id: str, status: ReleaseStatus, detail: str, at: str) -> None:
        """Change the release status and append the event inside one transaction."""
        if tx.run(_SET_STATUS, id=release_id, status=status.value).single() is None:
            raise UnknownReleaseError(release_id)
        tx.run(_EVENT, at=at, action=f"status:{status.value}", id=release_id, detail=detail).consume()

    def activate(self, release_id: str) -> str | None:
        """Atomically point readers at ``release_id``. Returns the previously active release id."""
        with self._driver.session(database=self._db) as s:
            result: str | None = s.execute_write(self._activate_tx, release_id, self._clock.now_iso())
            return result

    @staticmethod
    def _activate_tx(tx: ManagedTransaction, release_id: str, at: str) -> str | None:
        """Make the release active and retire the previous one, returning the previous id."""
        record = tx.run(_ACTIVATE, id=release_id, at=at).single()
        if record is None:
            raise UnknownReleaseError(release_id)
        old = record["old"]
        tx.run(_EVENT, at=at, action="activated", id=release_id, detail=f"previous={old}").consume()
        return str(old) if old is not None else None

    def active(self) -> ReleaseRecord | None:
        """Return the active release, or None when none is active."""
        rows = self._q(_ACTIVE)
        return _record(dict(rows[0]["r"])) if rows else None

    def previous(self) -> str | None:
        """The release that was active before the current one (the rollback target)."""
        rows = self._q(_PREVIOUS)
        return str(rows[0]["prev"]) if rows and rows[0]["prev"] is not None else None

    def get(self, release_id: str) -> ReleaseRecord | None:
        """Return one release record, or None when the id is unknown."""
        rows = self._q(_GET, id=release_id)
        return _record(dict(rows[0]["r"])) if rows else None

    def list_releases(self) -> list[ReleaseRecord]:
        """Return every release record."""
        return [_record(dict(r["r"])) for r in self._q(_LIST)]

    def history(self) -> list[ReleaseEvent]:
        """Return the release events, oldest first."""
        return [
            ReleaseEvent(str(e["at"]), str(e["action"]), str(e["release_id"]), str(e.get("detail") or ""))
            for e in (dict(r["e"]) for r in self._q(_HISTORY))
        ]
