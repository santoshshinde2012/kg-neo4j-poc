from __future__ import annotations

from dataclasses import replace

from kg_poc.domain.extraction import InstructionDraft, SettingsTable, TableRow
from kg_poc.domain.model import EntityKind
from kg_poc.domain.ontology import SETTINGS_HEADER
from kg_poc.ingest.extract.text import normalize
from kg_poc.ingest.passages import SectionAndRowPassageBuilder, row_passage_id
from kg_poc.ingest.resolve import VocabularyResolver
from kg_poc.ingest.validate import ContractValidator
from tests.helpers import doc, small_batch


def draft(**overrides: object) -> InstructionDraft:
    base = InstructionDraft(
        doc_version_id="MAN-T@1",
        sha256="a" * 64,
        appliance_id="AP-1",
        region="EU",
        page=2,
        section="Cooking guide",
        row=1,
        passage_id="MAN-T@1:p2:t1:r1",
        food_mention="Chicken wings",
        mode_mention="Convection",
        food_candidates=("FOOD-CHICKEN-WINGS",),
        mode_candidates=("MODE-CONVECTION",),
        temperature_text="200",
        temperature_value=200.0,
        unit="°C",
        cook_time="25 to 30 minutes",
        accessory="Wire rack",
        markers=("F1",),
        footnotes={"F1": "Preheat the oven first."},
    )
    return replace(base, **overrides)  # type: ignore[arg-type]


def test_valid_draft_becomes_a_scoped_assertion_with_stable_id() -> None:
    accepted, held = ContractValidator().validate([draft()])
    assert held == []
    u = accepted[0]
    assert (u.appliance_id, u.food_id, u.mode_id, u.temperature_value, u.unit) == (
        "AP-1",
        "FOOD-CHICKEN-WINGS",
        "MODE-CONVECTION",
        200.0,
        "°C",
    )
    assert u.qualifiers[0].resolved
    again, _ = ContractValidator().validate([draft()])
    assert again[0].assertion_id == u.assertion_id
    other, _ = ContractValidator().validate([draft(accessory="Baking tray")])
    assert other[0].assertion_id != u.assertion_id


def test_each_contract_rule_holds_a_bad_row_for_review() -> None:
    cases = {
        "missing required field 'cook_time'": draft(cook_time=""),
        "not in the governed vocabulary": draft(mode_candidates=()),
        "matches several entities": draft(food_candidates=("FOOD-CHICKEN-WINGS", "FOOD-WHOLE-CHICKEN")),
        "unit '°F' is not in the contract": draft(unit="°F"),
        "is not a single number": draft(temperature_text="180-200", temperature_value=None),
        "outside the plausible range": draft(temperature_text="900", temperature_value=900.0),
        "footnote F1 is cited but its text was not found": draft(footnotes={"F1": None}),
    }
    for expected, bad in cases.items():
        accepted, held = ContractValidator().validate([bad])
        assert accepted == [], expected
        assert any(expected in r for r in held[0].reasons), (expected, held[0].reasons)


def test_validator_is_open_for_extra_rules() -> None:
    def no_baking_tray(d: InstructionDraft) -> list[str]:
        return ["baking tray rows need review"] if normalize(d.accessory) == "baking tray" else []

    accepted, held = ContractValidator(rules=[no_baking_tray]).validate([draft(accessory="Baking tray"), draft()])
    assert len(accepted) == 1
    assert held[0].reasons == ("baking tray rows need review",)


def test_resolver_returns_every_candidate() -> None:
    resolver = VocabularyResolver(small_batch().entities)
    assert resolver.candidates(EntityKind.FOOD, "CHICKEN  wings") == ("FOOD-CHICKEN-WINGS",)
    assert resolver.candidates(EntityKind.FOOD, "chicken") == ("FOOD-CHICKEN-WINGS", "FOOD-WHOLE-CHICKEN")
    assert resolver.candidates(EntityKind.MODE, "Chicken wings") == ()


def test_row_passage_keeps_header_cells_and_footnote_text_together() -> None:
    table = SettingsTable(
        "MAN-T@1",
        "Cooking guide",
        SETTINGS_HEADER,
        (
            TableRow(
                3,
                2,
                dict(
                    zip(
                        SETTINGS_HEADER,
                        ["Chicken wings", "Convection", "200", "°C", "25 minutes", "Wire rack", "F1"],
                        strict=True,
                    )
                ),
            ),
        ),
        {"F1": "Preheat the oven first."},
        (2, 3),
    )
    passages = SectionAndRowPassageBuilder().build(doc(), [], [table])
    assert len(passages) == 1
    p = passages[0]
    assert p.passage_id == row_passage_id("MAN-T@1", 3, 1, 2) == "MAN-T@1:p3:t1:r2"
    assert "Temperature: 200; Unit: °C;" in p.text
    assert p.text.endswith("Footnotes: F1: Preheat the oven first.")
    assert (p.evidence.page, p.evidence.row, p.evidence.section) == (3, 2, "Cooking guide")
