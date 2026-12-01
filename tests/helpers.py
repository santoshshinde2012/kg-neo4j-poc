"""Shared test data builders."""

from __future__ import annotations

from pathlib import Path

from kg_poc.docint.access import Requester
from kg_poc.domain.model import (
    Appliance,
    Entity,
    EntityKind,
    EvidenceRef,
    GraphBatch,
    Manual,
    Passage,
    Qualifier,
    UseInstruction,
)

ROOT = Path(__file__).resolve().parents[1]
DATASETS = ROOT / "data" / "datasets"
V1 = DATASETS / "v1"
V2 = DATASETS / "v2"

# Who the sample files are labeled for: every group named in the manifests of data/ and examples/.
ANALYST = Requester.of("analyst", ("procurement", "legal", "risk", "finance"))


def project_text() -> str:
    """The README with the two pages it hands the long reference material to, read as one text."""
    pages = (ROOT / "README.md", ROOT / "docs" / "overview.md", ROOT / "docs" / "reference.md")
    return "\n".join(p.read_text(encoding="utf-8") for p in pages)


def doc(version: str = "1", appliance_id: str = "AP-1") -> Manual:
    return Manual(
        doc_id="MAN-T",
        version=version,
        appliance_id=appliance_id,
        region="EU",
        sha256="a" * 64,
        source_path="manuals/t.md",
        media_type="md",
    )


def evidence(row: int = 1, page: int = 2) -> EvidenceRef:
    return EvidenceRef("MAN-T@1", "a" * 64, page, "Cooking guide", row)


def instruction(**overrides: object) -> UseInstruction:
    base: dict[str, object] = {
        "assertion_id": "UI-1",
        "appliance_id": "AP-1",
        "food_id": "FOOD-CHICKEN-WINGS",
        "mode_id": "MODE-CONVECTION",
        "region": "EU",
        "temperature_text": "200",
        "temperature_value": 200.0,
        "unit": "°C",
        "accessory": "Wire rack",
        "cook_time": "25 to 30 minutes",
        "qualifiers": (Qualifier("F1", "Preheat the oven first."),),
        "evidence": evidence(),
        "passage_id": "MAN-T@1:p2:t1:r1",
        "food_mention": "Chicken wings",
        "mode_mention": "Convection",
        "extraction_run": "test",
    }
    base.update(overrides)
    return UseInstruction(**base)  # type: ignore[arg-type]


def row_passage(text: str | None = None, ev: EvidenceRef | None = None, pid: str = "MAN-T@1:p2:t1:r1") -> Passage:
    return Passage(
        passage_id=pid,
        text=text
        or (
            "Cooking guide table (Cooking guide), manual MAN-T@1. Food: Chicken wings; Mode: Convection; "
            "Temperature: 200; Unit: °C; Cook time: 25 to 30 minutes; Accessory: Wire rack; Notes: F1. "
            "Footnotes: F1: Preheat the oven first."
        ),
        evidence=ev or evidence(),
        kind="table_row",
    )


def small_batch() -> GraphBatch:
    entities = (
        Entity(EntityKind.FOOD, "FOOD-CHICKEN-WINGS", "Chicken wings", ("Chicken",)),
        Entity(EntityKind.FOOD, "FOOD-WHOLE-CHICKEN", "Whole chicken", ("Chicken",)),
        Entity(EntityKind.MODE, "MODE-CONVECTION", "Convection"),
        Entity(EntityKind.FEATURE, "FEAT-FAN", "Convection fan"),
        Entity(EntityKind.APPLIANCE, "AP-1", "Test Oven 1"),
    )
    return GraphBatch(
        entities=entities,
        appliances=(Appliance("AP-1", "Test Oven 1", "Built-in oven", "EU", ("FEAT-FAN",)),),
        documents=(Manual("MAN-T", "1", "AP-1", "EU", "a" * 64, "manuals/t.md", "md"),),
        instructions=(instruction(),),
    )
