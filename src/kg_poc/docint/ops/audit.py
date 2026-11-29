"""The audit trail: who did what to which thing, when. Append-only; nothing here edits or removes an event."""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

from kg_poc.ports import Clock


@dataclass(frozen=True, slots=True)
class AuditEvent:
    at: str
    actor: str
    action: str  # ingest, ask, feedback, report, delete, canary, compare
    subject: str
    detail: Mapping[str, Any] = field(default_factory=dict)


class AuditSink(Protocol):
    def record(self, event: AuditEvent) -> None: ...

    def events(self) -> list[AuditEvent]: ...


class InMemoryAuditSink:
    def __init__(self) -> None:
        self._events: list[AuditEvent] = []

    def record(self, event: AuditEvent) -> None:
        self._events.append(event)

    def events(self) -> list[AuditEvent]:
        return list(self._events)


class JsonlAuditSink:
    """One JSON object per line, appended. The file is the record; reading it back never rewrites it."""

    def __init__(self, path: Path) -> None:
        self._path = path

    def record(self, event: AuditEvent) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        line = json.dumps(
            {
                "at": event.at,
                "actor": event.actor,
                "action": event.action,
                "subject": event.subject,
                "detail": dict(event.detail),
            },
            sort_keys=True,
        )
        with self._path.open("a", encoding="utf-8") as handle:
            handle.write(line + "\n")

    def events(self) -> list[AuditEvent]:
        if not self._path.is_file():
            return []
        rows = (json.loads(line) for line in self._path.read_text(encoding="utf-8").splitlines() if line.strip())
        return [AuditEvent(r["at"], r["actor"], r["action"], r["subject"], r["detail"]) for r in rows]


class Auditor:
    """Stamps events with the time and the actor, so callers say only what happened."""

    def __init__(self, sink: AuditSink, clock: Clock, actor: str = "system") -> None:
        self._sink = sink
        self._clock = clock
        self.actor = actor

    def log(self, action: str, subject: str, *, actor: str | None = None, **detail: Any) -> AuditEvent:
        event = AuditEvent(self._clock.now_iso(), actor or self.actor, action, subject, detail)
        self._sink.record(event)
        return event

    def events(self, action: str | None = None) -> list[AuditEvent]:
        return [e for e in self._sink.events() if action is None or e.action == action]
