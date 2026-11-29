"""Readiness probe for the in-memory backend (offline mode): there is no server, so only the release matters."""

from __future__ import annotations

from kg_poc.domain.health import HealthItem
from kg_poc.ports import ReleaseReader


class InMemoryHealthProbe:
    def __init__(self, registry: ReleaseReader) -> None:
        self._registry = registry

    def check(self) -> list[HealthItem]:
        active = self._registry.active()
        release = (
            HealthItem("active-release", True, f"{active.manifest.release_id} ({active.manifest.dataset})")
            if active
            else HealthItem("active-release", False, "none yet (state lasts one process; run seed first)")
        )
        return [HealthItem("server", True, "in-memory backend, nothing to connect to"), release]
