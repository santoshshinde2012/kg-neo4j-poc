"""The front door itself: content hash, true type, then every registered check, in order."""

from __future__ import annotations

import hashlib
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from kg_poc.docint.frontdoor.checks import IntakeCheck
from kg_poc.docint.frontdoor.types import MagicTypeDetector, TypeDetector


@dataclass(frozen=True, slots=True)
class Intake:
    """The result of the front door for one file: type, hash and any reason to hold it."""

    path: Path
    sha256: str
    doc_type: str
    notes: tuple[str, ...] = ()
    stop_reason: str | None = None  # why the file must not be read; it goes to the review queue


def sha256_of(path: Path) -> str:
    """Return the SHA-256 hash of the file."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 16), b""):
            digest.update(block)
    return digest.hexdigest()


class FrontDoor:
    """Intake for every file: detect the true type, run the checks and hash the content."""

    def __init__(self, checks: Iterable[IntakeCheck] = (), detector: TypeDetector | None = None) -> None:
        """Create the front door."""
        self._checks = tuple(checks)
        self._detector = detector or MagicTypeDetector()

    def inspect(self, path: Path) -> Intake:
        """What the front door says about one file (hash, true type, notes, and why it would be stopped)."""
        detected = self._detector.detect(path)
        notes = (detected.note,) if detected.note else ()
        stop: str | None = None
        for check in self._checks:
            stop = check.check(path, detected.name)
            if stop:
                break
        return Intake(path, sha256_of(path), detected.name, notes, stop)
