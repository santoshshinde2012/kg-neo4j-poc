"""Clocks: the system clock, and a fixed clock for deterministic tests."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta


class SystemClock:
    """Clock that reads the real UTC time."""

    def now_iso(self) -> str:
        """Return the current UTC time as an ISO 8601 string."""
        return datetime.now(UTC).replace(microsecond=0).isoformat()


class FixedClock:
    """Clock that always returns the same time, for tests and repeatable captures."""

    def __init__(self, start: datetime | None = None, step_seconds: int = 1) -> None:
        """Create the fixed clock."""
        self._t = start or datetime(2026, 1, 1, tzinfo=UTC)
        self._step = timedelta(seconds=step_seconds)

    def now_iso(self) -> str:
        """Return the fixed time this clock was created with."""
        current = self._t
        self._t += self._step
        return current.isoformat()
