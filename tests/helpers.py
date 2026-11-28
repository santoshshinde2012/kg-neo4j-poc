"""Shared test data builders."""

from __future__ import annotations

from pathlib import Path

from kg_poc.domain.model import (
    Entity,
    EntityKind,
    EvidenceRef,
    GraphBatch,
    LabelDocument,
    Passage,
    Product,
    Qualifier,
    UseInstruction,
)

ROOT = Path(__file__).resolve().parents[1]
DATASETS = ROOT / "data" / "datasets"
V1 = DATASETS / "v1"
V2 = DATASETS / "v2"


def doc(version: str = "1", product_id: str = "P-1") -> LabelDocument:
    return LabelDocument(
        doc_id="LBL-T",
        version=version,
        product_id=product_id,
        market="M1",
        sha256="a" * 64,
        source_path="labels/t.md",
        media_type="md",
    )


def evidence(row: int = 1, page: int = 2) -> EvidenceRef:
    return EvidenceRef("LBL-T@1", "a" * 64, page, "Directions for use", row)


def instruction(**overrides: object) -> UseInstruction:
    base: dict[str, object] = {
        "assertion_id": "UI-1",
        "product_id": "P-1",
        "crop_id": "CROP-B",
        "pest_id": "PEST-C",
        "market": "M1",
        "rate_text": "0.5",
        "rate_value": 0.5,
        "unit": "L/ha",
        "method": "Foliar spray",
        "timing": "At first sign of the pest",
        "qualifiers": (Qualifier("F1", "Twice per season at most."),),
        "evidence": evidence(),
        "passage_id": "LBL-T@1:p2:t1:r1",
        "crop_mention": "Crop B",
        "pest_mention": "Pest C",
        "extraction_run": "test",
    }
    base.update(overrides)
    return UseInstruction(**base)  # type: ignore[arg-type]


def row_passage(text: str | None = None, ev: EvidenceRef | None = None, pid: str = "LBL-T@1:p2:t1:r1") -> Passage:
    return Passage(
        passage_id=pid,
        text=text
        or (
            "Use-rate table (Directions for use), label LBL-T@1. Crop: Crop B; Pest: Pest C; Rate: 0.5; Unit: L/ha; "
            "Timing: At first sign of the pest; Method: Foliar spray; Notes: F1. "
            "Footnotes: F1: Twice per season at most."
        ),
        evidence=ev or evidence(),
        kind="table_row",
    )


def small_batch() -> GraphBatch:
    entities = (
        Entity(EntityKind.CROP, "CROP-B", "Crop B", ("Group BE crop",)),
        Entity(EntityKind.CROP, "CROP-E", "Crop E", ("Group BE crop",)),
        Entity(EntityKind.PEST, "PEST-C", "Pest C"),
        Entity(EntityKind.INGREDIENT, "ING-X", "Ingredient X"),
        Entity(EntityKind.PRODUCT, "P-1", "Product One"),
    )
    return GraphBatch(
        entities=entities,
        products=(Product("P-1", "Product One", "SC", "M1", ("ING-X",)),),
        documents=(LabelDocument("LBL-T", "1", "P-1", "M1", "a" * 64, "labels/t.md", "md"),),
        instructions=(instruction(),),
    )
