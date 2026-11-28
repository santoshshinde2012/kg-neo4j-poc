"""Clocks: the system clock, and a fixed clock for deterministic tests."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta


class SystemClock:
    def now_iso(self) -> str:
        return datetime.now(UTC).replace(microsecond=0).isoformat()


class FixedClock:
    def __init__(self, start: datetime | None = None, step_seconds: int = 1) -> None:
        self._t = start or datetime(2026, 1, 1, tzinfo=UTC)
        self._step = timedelta(seconds=step_seconds)

    def now_iso(self) -> str:
        current = self._t
        self._t += self._step
        return current.isoformat()
