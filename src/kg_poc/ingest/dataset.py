"""Where a dataset comes from.

The pipeline asks a ``DatasetSource``; this one reads a local folder that stands in for catalog, vocabulary and
object storage. A database or an object store would be another source.
"""

from __future__ import annotations

from pathlib import Path
from typing import Protocol

from kg_poc.domain.model import Entity, Manual
from kg_poc.ingest.acquire import LocalAcquirer
from kg_poc.ingest.catalog import CatalogEntry, load_catalog, load_vocabulary


class Acquirer(Protocol):
    """Port for the acquirer."""

    def acquire(self, entry: CatalogEntry) -> tuple[Manual, Path]:
        """Read a catalog entry and return its manual record and file."""


class DatasetSource(Protocol):
    """Port for the dataset source."""

    def catalog(self, dataset_dir: Path) -> list[CatalogEntry]:
        """Load the catalog of a dataset folder."""

    def vocabulary(self, dataset_dir: Path) -> list[Entity]:
        """Load the vocabulary of a dataset folder."""

    def acquirer(self, dataset_dir: Path) -> Acquirer:
        """Return the acquirer for a dataset folder."""


class FolderDataset:
    """A dataset kept in a folder: catalog, vocabulary and the files."""

    def catalog(self, dataset_dir: Path) -> list[CatalogEntry]:
        """Load the catalog of a dataset folder."""
        return load_catalog(dataset_dir / "catalog.csv")

    def vocabulary(self, dataset_dir: Path) -> list[Entity]:
        """Load the vocabulary of a dataset folder."""
        return list(load_vocabulary(dataset_dir / "vocabulary.json"))

    def acquirer(self, dataset_dir: Path) -> Acquirer:
        """Return the acquirer for a dataset folder."""
        return LocalAcquirer(dataset_dir)
