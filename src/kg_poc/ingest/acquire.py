"""Acquisition: follow the catalog's manual links, hash the original and record its identity."""

from __future__ import annotations

import hashlib
from pathlib import Path

from kg_poc.domain.model import Manual
from kg_poc.ingest.catalog import CatalogEntry


def sha256_of(path: Path) -> str:
    """Return the SHA-256 hash of the file."""
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


class LocalAcquirer:
    """Resolves manual links against a local folder that stands in for object storage. Originals are never modified."""

    def __init__(self, root: Path) -> None:
        """Create the local acquirer."""
        self._root = root

    def acquire(self, entry: CatalogEntry) -> tuple[Manual, Path]:
        """Read a catalog entry from disk and build its manual record."""
        path = (self._root / entry.manual_file).resolve()
        if not path.is_relative_to(self._root.resolve()):
            raise ValueError(f"manual link escapes the dataset folder: {entry.manual_file}")
        if not path.is_file():
            raise FileNotFoundError(f"manual file not found: {path}")
        doc = Manual(
            doc_id=entry.manual_id,
            version=entry.manual_version,
            appliance_id=entry.appliance.id,
            region=entry.appliance.region,
            sha256=sha256_of(path),
            source_path=entry.manual_file,
            media_type=path.suffix.lower().lstrip("."),
            supersedes_version=entry.supersedes_version,
        )
        return doc, path
