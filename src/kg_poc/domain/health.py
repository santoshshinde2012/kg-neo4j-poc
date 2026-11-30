"""Result of a health or readiness probe: one line per thing that was checked."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class HealthItem:
    """The result of one health check."""

    name: str
    ok: bool
    detail: str


def is_ready(items: Sequence[HealthItem]) -> bool:
    """Return whether every health item is OK."""
    return bool(items) and all(i.ok for i in items)
