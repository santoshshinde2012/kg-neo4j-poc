"""Product catalog and controlled vocabulary loaders (the starting point of the first slice)."""

from __future__ import annotations

import csv
import json
from dataclasses import dataclass
from pathlib import Path

from kg_poc.domain.model import Entity, EntityKind, Product


class CatalogError(ValueError):
    """The catalog or vocabulary file is malformed."""


@dataclass(frozen=True, slots=True)
class CatalogEntry:
    product: Product
    label_doc_id: str
    label_version: str
    label_file: str
    supersedes_version: str | None


_REQUIRED_COLUMNS = (
    "product_id",
    "product_name",
    "formulation",
    "market",
    "ingredient_ids",
    "label_doc_id",
    "label_version",
    "label_file",
    "supersedes_version",
)


def load_catalog(path: Path) -> list[CatalogEntry]:
    with path.open(newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        missing = [c for c in _REQUIRED_COLUMNS if c not in (reader.fieldnames or [])]
        if missing:
            raise CatalogError(f"{path}: missing columns {missing}")
        entries: list[CatalogEntry] = []
        for line, row in enumerate(reader, start=2):
            if not row["product_id"].strip():
                raise CatalogError(f"{path}:{line}: empty product_id")
            product = Product(
                id=row["product_id"].strip(),
                name=row["product_name"].strip(),
                formulation=row["formulation"].strip(),
                market=row["market"].strip(),
                ingredient_ids=tuple(i.strip() for i in row["ingredient_ids"].split(";") if i.strip()),
            )
            entries.append(
                CatalogEntry(
                    product=product,
                    label_doc_id=row["label_doc_id"].strip(),
                    label_version=row["label_version"].strip(),
                    label_file=row["label_file"].strip(),
                    supersedes_version=row["supersedes_version"].strip() or None,
                )
            )
    return entries


_VOCAB_KINDS = {"crops": EntityKind.CROP, "pests": EntityKind.PEST, "ingredients": EntityKind.INGREDIENT}


def load_vocabulary(path: Path) -> list[Entity]:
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


def product_entities(entries: list[CatalogEntry]) -> list[Entity]:
    return [Entity(kind=EntityKind.PRODUCT, id=e.product.id, name=e.product.name) for e in entries]
