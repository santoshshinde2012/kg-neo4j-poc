from __future__ import annotations

from dataclasses import replace

from kg_poc.domain.extraction import InstructionDraft, TableRow, UseRateTable
from kg_poc.domain.model import EntityKind
from kg_poc.domain.ontology import USE_RATE_HEADER
from kg_poc.ingest.extract.text import normalize
from kg_poc.ingest.passages import SectionAndRowPassageBuilder, row_passage_id
from kg_poc.ingest.resolve import VocabularyResolver
from kg_poc.ingest.validate import ContractValidator
from tests.helpers import doc, small_batch


def draft(**overrides: object) -> InstructionDraft:
    base = InstructionDraft(
        doc_version_id="LBL-T@1",
        sha256="a" * 64,
        product_id="P-1",
        market="M1",
        page=2,
        section="Directions for use",
        row=1,
        passage_id="LBL-T@1:p2:t1:r1",
        crop_mention="Crop B",
        pest_mention="Pest C",
        crop_candidates=("CROP-B",),
        pest_candidates=("PEST-C",),
        rate_text="0.5",
        rate_value=0.5,
        unit="L/ha",
        timing="Early",
        method="Foliar spray",
        markers=("F1",),
        footnotes={"F1": "Twice per season."},
    )
    return replace(base, **overrides)  # type: ignore[arg-type]


def test_valid_draft_becomes_a_scoped_assertion_with_stable_id() -> None:
    accepted, held = ContractValidator().validate([draft()])
    assert held == []
    u = accepted[0]
    assert (u.product_id, u.crop_id, u.pest_id, u.rate_value, u.unit) == ("P-1", "CROP-B", "PEST-C", 0.5, "L/ha")
    assert u.qualifiers[0].resolved
    again, _ = ContractValidator().validate([draft()])
    assert again[0].assertion_id == u.assertion_id
    other, _ = ContractValidator().validate([draft(method="Soil drench")])
    assert other[0].assertion_id != u.assertion_id


def test_each_contract_rule_holds_a_bad_row_for_review() -> None:
    cases = {
        "missing required field 'timing'": draft(timing=""),
        "not in the governed vocabulary": draft(pest_candidates=()),
        "matches several entities": draft(crop_candidates=("CROP-B", "CROP-E")),
        "unit 'lb/ac' is not in the contract": draft(unit="lb/ac"),
        "is not a single number": draft(rate_text="0.5-0.7", rate_value=None),
        "outside the plausible range": draft(rate_text="50", rate_value=50.0),
        "footnote F1 is cited but its text was not found": draft(footnotes={"F1": None}),
    }
    for expected, bad in cases.items():
        accepted, held = ContractValidator().validate([bad])
        assert accepted == [], expected
        assert any(expected in r for r in held[0].reasons), (expected, held[0].reasons)


def test_validator_is_open_for_extra_rules() -> None:
    def no_soil_drench(d: InstructionDraft) -> list[str]:
        return ["soil drench needs review"] if normalize(d.method) == "soil drench" else []

    accepted, held = ContractValidator(rules=[no_soil_drench]).validate([draft(method="Soil drench"), draft()])
    assert len(accepted) == 1
    assert held[0].reasons == ("soil drench needs review",)


def test_resolver_returns_every_candidate() -> None:
    resolver = VocabularyResolver(small_batch().entities)
    assert resolver.candidates(EntityKind.CROP, "CROP b") == ("CROP-B",)
    assert resolver.candidates(EntityKind.CROP, "group be crop") == ("CROP-B", "CROP-E")
    assert resolver.candidates(EntityKind.PEST, "Crop B") == ()


def test_row_passage_keeps_header_cells_and_footnote_text_together() -> None:
    table = UseRateTable(
        "LBL-T@1",
        "Directions for use",
        USE_RATE_HEADER,
        (
            TableRow(
                3,
                2,
                dict(zip(USE_RATE_HEADER, ["Crop B", "Pest C", "0.5", "L/ha", "Early", "Foliar", "F1"], strict=True)),
            ),
        ),
        {"F1": "Twice per season."},
        (2, 3),
    )
    passages = SectionAndRowPassageBuilder().build(doc(), [], [table])
    assert len(passages) == 1
    p = passages[0]
    assert p.passage_id == row_passage_id("LBL-T@1", 3, 1, 2) == "LBL-T@1:p3:t1:r2"
    assert "Rate: 0.5; Unit: L/ha;" in p.text
    assert p.text.endswith("Footnotes: F1: Twice per season.")
    assert (p.evidence.page, p.evidence.row, p.evidence.section) == (3, 2, "Directions for use")
