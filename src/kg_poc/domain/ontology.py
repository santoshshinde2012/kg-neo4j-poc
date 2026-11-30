"""The ontology contract (the hybrid design article).

Entity types, required fields, units and the only permitted relationships.

Extraction, the graph writer, the graph queries and the release validators all read this one module, so nobody
interprets the domain separately. The Neo4j adapter maps each relationship below to a fixed, parameterized statement;
no label or relationship type is ever built from input data.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

SCHEMA_VERSION: Final = "manual-slice/1"


@dataclass(frozen=True, slots=True)
class RelationshipRule:
    """One relation the ontology allows between two entity kinds."""

    type: str
    source: str
    target: str


RELATIONSHIPS: Final[tuple[RelationshipRule, ...]] = (
    RelationshipRule("HAS_FEATURE", "Appliance", "Feature"),
    RelationshipRule("HAS_MANUAL", "Appliance", "Manual"),
    RelationshipRule("FOR_APPLIANCE", "UseInstruction", "Appliance"),
    RelationshipRule("FOR_FOOD", "UseInstruction", "Food"),
    RelationshipRule("IN_MODE", "UseInstruction", "Mode"),
    RelationshipRule("STATED_IN", "UseInstruction", "Manual"),
)

NODE_LABELS: Final[frozenset[str]] = frozenset({"Appliance", "Feature", "Food", "Mode", "Manual", "UseInstruction"})

REQUIRED_INSTRUCTION_FIELDS: Final[tuple[str, ...]] = (
    "appliance_id",
    "food_id",
    "mode_id",
    "region",
    "temperature_text",
    "unit",
    "accessory",
    "cook_time",
    "passage_id",
)

ALLOWED_UNITS: Final[frozenset[str]] = frozenset({"°C"})

# Temperatures outside these bounds are treated as extraction errors and held for review.
TEMPERATURE_BOUNDS: Final[dict[str, tuple[float, float]]] = {"°C": (30.0, 300.0)}

SETTINGS_HEADER: Final[tuple[str, ...]] = ("food", "mode", "temperature", "unit", "cook time", "accessory", "notes")


def is_permitted(rel_type: str, source: str, target: str) -> bool:
    """Return whether the ontology allows the relation between two classes."""
    return RelationshipRule(rel_type, source, target) in RELATIONSHIPS


# Lookup structure, not domain meaning: (:Alias)-[:NAMES]->(entity) supports name resolution with visible ambiguity.
LOOKUP_RELATIONSHIPS: Final[frozenset[str]] = frozenset({"NAMES"})
