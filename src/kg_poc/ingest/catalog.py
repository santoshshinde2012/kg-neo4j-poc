"""Appliance catalog and controlled vocabulary loaders (the starting point of the first slice)."""

from __future__ import annotations

import csv
import json
from dataclasses import dataclass
from pathlib import Path

from kg_poc.domain.model import Appliance, Entity, EntityKind


class CatalogError(ValueError):
    """The catalog or vocabulary file is malformed."""


@dataclass(frozen=True, slots=True)
class CatalogEntry:
    """One manual in the dataset catalog."""

    appliance: Appliance
    manual_id: str
    manual_version: str
    manual_file: str
    supersedes_version: str | None


_REQUIRED_COLUMNS = (
    "appliance_id",
    "appliance_name",
    "category",
    "region",
    "feature_ids",
    "manual_id",
    "manual_version",
    "manual_file",
    "supersedes_version",
)


def load_catalog(path: Path) -> list[CatalogEntry]:
    """Load the document catalog from a CSV file."""
    with path.open(newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        missing = [c for c in _REQUIRED_COLUMNS if c not in (reader.fieldnames or [])]
        if missing:
            raise CatalogError(f"{path}: missing columns {missing}")
        entries: list[CatalogEntry] = []
        for line, row in enumerate(reader, start=2):
            if not row["appliance_id"].strip():
                raise CatalogError(f"{path}:{line}: empty appliance_id")
            appliance = Appliance(
                id=row["appliance_id"].strip(),
                name=row["appliance_name"].strip(),
                category=row["category"].strip(),
                region=row["region"].strip(),
                feature_ids=tuple(i.strip() for i in row["feature_ids"].split(";") if i.strip()),
            )
            entries.append(
                CatalogEntry(
                    appliance=appliance,
                    manual_id=row["manual_id"].strip(),
                    manual_version=row["manual_version"].strip(),
                    manual_file=row["manual_file"].strip(),
                    supersedes_version=row["supersedes_version"].strip() or None,
                )
            )
    return entries


_VOCAB_KINDS = {"foods": EntityKind.FOOD, "modes": EntityKind.MODE, "features": EntityKind.FEATURE}


def load_vocabulary(path: Path) -> list[Entity]:
    """Load the vocabulary of foods, modes and places from a file."""
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise CatalogError(f"{path}: expected a JSON object")
    entities: list[Entity] = []
    for key, kind in _VOCAB_KINDS.items():
        for item in raw.get(key, []):
            try:
                entities.append(
                    Entity(
                        kind=kind,
                        id=str(item["id"]),
                        name=str(item["name"]),
                        aliases=tuple(str(a) for a in item.get("aliases", [])),
                    )
                )
            except (KeyError, TypeError) as exc:
                raise CatalogError(f"{path}: bad {key} entry {item!r}") from exc
    ids = [e.id for e in entities]
    if len(ids) != len(set(ids)):
        raise CatalogError(f"{path}: duplicate governed ids")
    return entities


def appliance_entities(entries: list[CatalogEntry]) -> list[Entity]:
    """Build the appliance entities from the catalog."""
    return [Entity(kind=EntityKind.APPLIANCE, id=e.appliance.id, name=e.appliance.name) for e in entries]
