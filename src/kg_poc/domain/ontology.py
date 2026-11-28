"""The ontology contract (article 052): entity types, required fields, units and the only permitted relationships.

Extraction, the graph writer, the graph queries and the release validators all read this one module, so nobody
interprets the domain separately. The Neo4j adapter maps each relationship below to a fixed, parameterized statement;
no label or relationship type is ever built from input data.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

SCHEMA_VERSION: Final = "label-slice/1"


@dataclass(frozen=True, slots=True)
class RelationshipRule:
    type: str
    source: str
    target: str


RELATIONSHIPS: Final[tuple[RelationshipRule, ...]] = (
    RelationshipRule("CONTAINS", "Product", "ActiveIngredient"),
    RelationshipRule("HAS_LABEL", "Product", "LabelDocument"),
    RelationshipRule("FOR_PRODUCT", "UseInstruction", "Product"),
    RelationshipRule("ON_CROP", "UseInstruction", "Crop"),
    RelationshipRule("TARGETS", "UseInstruction", "Pest"),
    RelationshipRule("STATED_IN", "UseInstruction", "LabelDocument"),
)

NODE_LABELS: Final[frozenset[str]] = frozenset(
    {"Product", "ActiveIngredient", "Crop", "Pest", "LabelDocument", "UseInstruction"}
)

REQUIRED_INSTRUCTION_FIELDS: Final[tuple[str, ...]] = (
    "product_id",
    "crop_id",
    "pest_id",
    "market",
    "rate_text",
    "unit",
    "method",
    "timing",
    "passage_id",
)

ALLOWED_UNITS: Final[frozenset[str]] = frozenset({"L/ha", "mL/ha", "kg/ha", "g/ha"})

# Rates outside these bounds are treated as extraction errors and held for review (placeholder bounds).
RATE_BOUNDS: Final[dict[str, tuple[float, float]]] = {
    "L/ha": (0.01, 10.0),
    "mL/ha": (1.0, 10_000.0),
    "kg/ha": (0.01, 10.0),
    "g/ha": (1.0, 10_000.0),
}

USE_RATE_HEADER: Final[tuple[str, ...]] = ("crop", "pest", "rate", "unit", "timing", "method", "notes")


def is_permitted(rel_type: str, source: str, target: str) -> bool:
    return RelationshipRule(rel_type, source, target) in RELATIONSHIPS


# Lookup structure, not domain meaning: (:Alias)-[:NAMES]->(entity) supports name resolution with visible ambiguity.
LOOKUP_RELATIONSHIPS: Final[frozenset[str]] = frozenset({"NAMES"})
