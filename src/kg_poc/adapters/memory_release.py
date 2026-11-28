"""In-memory release registry with the same semantics as the Neo4j one."""

from __future__ import annotations

from dataclasses import replace

from kg_poc.domain.release import ReleaseEvent, ReleaseManifest, ReleaseRecord, ReleaseStatus
from kg_poc.ports import Clock


class UnknownReleaseError(KeyError):
    pass


class InMemoryReleaseRegistry:
    def __init__(self, clock: Clock) -> None:
        self._clock = clock
        self._records: dict[str, ReleaseRecord] = {}
        self._active: str | None = None
        self._previous: str | None = None
        self._events: list[ReleaseEvent] = []

    def ensure_schema(self) -> None:
        return None

    def reset_all(self) -> None:
        self._records.clear()
        self._events.clear()
        self._active = self._previous = None

    def next_release_id(self) -> str:
        return f"R{len(self._records) + 1:04d}"

    def register(self, manifest: ReleaseManifest) -> None:
        if manifest.release_id in self._records:
            raise ValueError(f"release {manifest.release_id} already exists")
        self._records[manifest.release_id] = ReleaseRecord(manifest, ReleaseStatus.CANDIDATE)
        self._event("registered", manifest.release_id, manifest.dataset)

    def set_status(self, release_id: str, status: ReleaseStatus, detail: str = "") -> None:
        record = self._require(release_id)
        self._records[release_id] = replace(record, status=status)
        self._event(f"status:{status.value}", release_id, detail)

    def activate(self, release_id: str) -> str | None:
        record = self._require(release_id)
        old = self._active
        if old is not None and old != release_id:
            self._records[old] = replace(self._records[old], status=ReleaseStatus.RETIRED)
            self._previous = old
        self._records[release_id] = replace(record, status=ReleaseStatus.ACTIVE)
        self._active = release_id
        self._event("activated", release_id, f"previous={old}")
        return old

    def active(self) -> ReleaseRecord | None:
        return self._records[self._active] if self._active else None

    def previous(self) -> str | None:
        return self._previous

    def get(self, release_id: str) -> ReleaseRecord | None:
        return self._records.get(release_id)

    def list_releases(self) -> list[ReleaseRecord]:
        return [self._records[k] for k in sorted(self._records)]

    def history(self) -> list[ReleaseEvent]:
        return list(self._events)

    def _require(self, release_id: str) -> ReleaseRecord:
        record = self._records.get(release_id)
        if record is None:
            raise UnknownReleaseError(release_id)
        return record

    def _event(self, action: str, release_id: str, detail: str) -> None:
        self._events.append(ReleaseEvent(self._clock.now_iso(), action, release_id, detail))
