"""The front door: every file passes here before a reader sees it.

Part 2 does the two jobs every file needs first: find a stable content hash (so a second copy is recognized) and name
the file type. The remaining jobs (true type from content, malware signatures, password protection, archives and
limits) are added with the readers in the document-types part.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class Intake:
    path: Path
    sha256: str
    doc_type: str


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 16), b""):
            digest.update(block)
    return digest.hexdigest()


class FrontDoor:
    def inspect(self, path: Path) -> Intake:
        return Intake(path, sha256_of(path), path.suffix.lower().lstrip(".") or "unknown")
