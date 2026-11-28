"""Acquisition: follow the catalog's label links, hash the original and record its identity."""

from __future__ import annotations

import hashlib
from pathlib import Path

from kg_poc.domain.model import LabelDocument
from kg_poc.ingest.catalog import CatalogEntry


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


class LocalAcquirer:
    """Resolves label links against a local folder that stands in for object storage. Originals are never modified."""

    def __init__(self, root: Path) -> None:
        self._root = root

    def acquire(self, entry: CatalogEntry) -> tuple[LabelDocument, Path]:
        path = (self._root / entry.label_file).resolve()
        if not path.is_relative_to(self._root.resolve()):
            raise ValueError(f"label link escapes the dataset folder: {entry.label_file}")
        if not path.is_file():
            raise FileNotFoundError(f"label file not found: {path}")
        doc = LabelDocument(
            doc_id=entry.label_doc_id,
            version=entry.label_version,
            product_id=entry.product.id,
            market=entry.product.market,
            sha256=sha256_of(path),
            source_path=entry.label_file,
            media_type=path.suffix.lower().lstrip("."),
            supersedes_version=entry.supersedes_version,
        )
        return doc, path
