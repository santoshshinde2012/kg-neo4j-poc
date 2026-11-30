"""Fault injectors for demonstrating and testing the release gate. They transform a build; nothing else changes."""

from __future__ import annotations

from dataclasses import replace
from typing import Protocol

from kg_poc.ingest.pipeline import BuildResult


class BuildFault(Protocol):
    """Port for the build fault."""

    @property
    def name(self) -> str:
        """Saved on every chunk it embeds, so a change of model is visible and old vectors are not mixed in."""

    def apply(self, build: BuildResult) -> BuildResult:
        """Return the build with this fault applied."""


class DropPassagesFault:
    """Simulates an index sync that silently skipped one document."""

    def __init__(self, doc_id: str) -> None:
        """Create the drop passages fault."""
        self._doc_id = doc_id
        self.name = f"drop-passages:{doc_id}"

    def apply(self, build: BuildResult) -> BuildResult:
        """Return the build with this fault applied."""
        kept = tuple(p for p in build.passages if not p.evidence.doc_version_id.startswith(f"{self._doc_id}@"))
        return replace(build, passages=kept)


class StaleTemperatureFault:
    """Simulates one graph fact that no longer matches its passage (for example a stale extraction cache).

    Changes the temperature on the appliance's first instruction in source order; every other assertion is untouched.
    """

    def __init__(self, appliance_id: str, temperature_text: str) -> None:
        """Create the stale temperature fault."""
        self._appliance_id = appliance_id
        self._rate = temperature_text
        self.name = f"stale-temperature:{appliance_id}:{temperature_text}"

    def apply(self, build: BuildResult) -> BuildResult:
        """Return the build with this fault applied."""
        targets = sorted(
            (u for u in build.batch.instructions if u.appliance_id == self._appliance_id),
            key=lambda u: (u.evidence.doc_version_id, u.evidence.page, u.evidence.row or 0),
        )
        if not targets:
            raise ValueError(f"stale-temperature: no instruction for appliance {self._appliance_id}")
        target = targets[0].assertion_id
        changed = tuple(
            replace(u, temperature_text=self._rate, temperature_value=float(self._rate))
            if u.assertion_id == target
            else u
            for u in build.batch.instructions
        )
        return replace(build, batch=replace(build.batch, instructions=changed))


def parse_fault(spec: str) -> BuildFault:
    """Parse a fault name from the command line."""
    kind, _, rest = spec.partition(":")
    if kind == "drop-passages" and rest:
        return DropPassagesFault(rest)
    if kind == "stale-temperature" and rest.count(":") == 1:
        appliance, temperature = rest.split(":")
        float(temperature)
        return StaleTemperatureFault(appliance, temperature)
    raise ValueError(
        f"unknown fault '{spec}'. Use drop-passages:<DOC_ID> or stale-temperature:<APPLIANCE_ID>:<TEMPERATURE>"
    )
