"""What a release build returns, and the error every release operation raises."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from kg_poc.domain.release import ReleaseManifest, ValidationReport
from kg_poc.ingest.pipeline import BuildResult


class ReleaseError(RuntimeError):
    """Raised for release."""

    pass


class Builder(Protocol):
    """Port for the builder that turns a dataset folder into release data."""

    def build(self, dataset_dir: Path) -> BuildResult:
        """Build the release data from a dataset folder."""


@dataclass(frozen=True, slots=True)
class CandidateResult:
    """A built candidate: its manifest, check results and whether it passed."""

    manifest: ReleaseManifest
    build: BuildResult
    validation: ValidationReport
    activated: bool = False
    previous: str | None = None
