"""Release manager: build a candidate beside the live release, validate it, switch the pointer, roll back.

This is an application release protocol, not a transaction across stores. Candidates are isolated because every
read is scoped by a pinned release id. The manager is the one entry point; building (``candidates``) and moving
readers (``switching``) are separate classes that it composes.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path
from typing import Protocol

from kg_poc.release.candidates import CandidateBuilder
from kg_poc.release.faults import BuildFault
from kg_poc.release.model import Builder, CandidateResult, ReleaseError
from kg_poc.release.switching import ReleaseSwitcher

__all__ = ["Builder", "CandidateResult", "ReleaseError", "ReleaseManager", "SchemaOwner"]


class SchemaOwner(Protocol):
    """Port for the schema owner."""

    def ensure_schema(self) -> None:
        """Nothing to create in memory."""


class ReleaseManager:
    """Builds, publishes, switches, rolls back and discards releases."""

    def __init__(
        self, *, candidates: CandidateBuilder, switcher: ReleaseSwitcher, schemas: Sequence[SchemaOwner]
    ) -> None:
        """Create the release manager."""
        self._candidates = candidates
        self._switcher = switcher
        self._schemas = tuple(schemas)

    def ensure_schema(self) -> None:
        """Nothing to create in memory."""
        for owner in self._schemas:
            owner.ensure_schema()

    def build_candidate(self, dataset_dir: Path, faults: Sequence[BuildFault] = ()) -> CandidateResult:
        """Build a candidate release without publishing it."""
        return self._candidates.build(dataset_dir, faults)

    def publish(self, dataset_dir: Path, faults: Sequence[BuildFault] = ()) -> CandidateResult:
        """Build a candidate, run the gates and switch when they pass."""
        result = self.build_candidate(dataset_dir, faults)
        if not result.validation.passed:
            return result
        previous = self.switch(result.manifest.release_id)
        return replace(result, activated=True, previous=previous)

    def switch(self, release_id: str) -> str | None:
        """Make the release the active one and return the previous release id."""
        return self._switcher.switch(release_id)

    def rollback(self) -> tuple[str, str | None]:
        """Return to the previous release and return the ids involved."""
        return self._switcher.rollback()

    def discard(self, release_id: str) -> None:
        """Discard a release that never went live."""
        self._switcher.discard(release_id)
