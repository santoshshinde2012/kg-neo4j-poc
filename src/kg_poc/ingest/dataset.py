"""Where a dataset comes from. The pipeline asks a ``DatasetSource``; this one reads a local folder that stands in for
catalog, vocabulary and object storage. A database or an object store would be another source."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol

from kg_poc.domain.model import Entity, Manual
from kg_poc.ingest.acquire import LocalAcquirer
from kg_poc.ingest.catalog import CatalogEntry, load_catalog, load_vocabulary


class Acquirer(Protocol):
    def acquire(self, entry: CatalogEntry) -> tuple[Manual, Path]: ...


class DatasetSource(Protocol):
    def catalog(self, dataset_dir: Path) -> list[CatalogEntry]: ...

    def vocabulary(self, dataset_dir: Path) -> list[Entity]: ...

    def acquirer(self, dataset_dir: Path) -> Acquirer: ...


class FolderDataset:
    def catalog(self, dataset_dir: Path) -> list[CatalogEntry]:
        return load_catalog(dataset_dir / "catalog.csv")

    def vocabulary(self, dataset_dir: Path) -> list[Entity]:
        return list(load_vocabulary(dataset_dir / "vocabulary.json"))

    def acquirer(self, dataset_dir: Path) -> Acquirer:
        return LocalAcquirer(dataset_dir)
