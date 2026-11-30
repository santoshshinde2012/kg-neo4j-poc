"""Release manifest and validation results (the hybrid design article, "Publish a release, not a reload")."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum


class ReleaseStatus(StrEnum):
    """The release status values."""

    CANDIDATE = "candidate"
    VALIDATED = "validated"
    ACTIVE = "active"
    RETIRED = "retired"
    FAILED = "failed"
    DISCARDED = "discarded"


@dataclass(frozen=True, slots=True)
class ReleaseManifest:
    """Immutable description of one compatible set of artifacts. Requests pin one manifest for a whole answer."""

    release_id: str
    created_at: str
    schema_version: str
    dataset: str
    graph_artifact: str
    passage_artifact: str
    documents: dict[str, str] = field(default_factory=dict)  # doc version id -> sha256
    counts: dict[str, int] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class ReleaseRecord:
    """A release's id, status and timestamps."""

    manifest: ReleaseManifest
    status: ReleaseStatus


@dataclass(frozen=True, slots=True)
class CheckResult:
    """The result of one release gate."""

    name: str
    passed: bool
    detail: str
    blocking: bool = True


@dataclass(frozen=True, slots=True)
class ValidationReport:
    """The result of validating extracted instructions."""

    release_id: str
    results: tuple[CheckResult, ...]

    @property
    def passed(self) -> bool:
        """Return whether validation found no errors."""
        return all(r.passed for r in self.results if r.blocking)


@dataclass(frozen=True, slots=True)
class ReleaseEvent:
    """Append-only history entry: what changed and when. Status fields alone would lose what we knew earlier."""

    at: str
    action: str
    release_id: str
    detail: str = ""
