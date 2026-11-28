"""The answer workflow end to end on in-memory adapters: every status is reachable and explicit."""

from __future__ import annotations

import pytest

from kg_poc.composition import App
from kg_poc.domain.answers import AnswerStatus
from kg_poc.domain.questions import UseContext
from kg_poc.release.faults import StaleTemperatureFault
from tests.helpers import V1, V2

TEMPERATURE_Q = "Which appliances can cook Chicken wings in Convection mode, and at what temperature?"
EU_WIRE_RACK = UseContext(region="EU", accessory="Wire rack")


@pytest.fixture
def app(memory_app: App) -> App:
    assert memory_app.releases.publish(V1).activated
    return memory_app


def _temperatures(app: App, ctx: UseContext, release: str | None = None) -> dict[str, str]:
    answer = app.answerer.answer(TEMPERATURE_Q, ctx, release)
    return {
        f.instruction.appliance_id: f"{f.instruction.temperature_text} {f.instruction.unit}" for f in answer.findings
    }


def test_which_question_is_answered_from_the_graph_with_citations(app: App) -> None:
    a = app.answerer.answer("Which appliances can cook Chicken wings in Convection mode?", UseContext())
    assert a.status is AnswerStatus.ANSWERED
    assert {f.instruction.appliance_id for f in a.findings} == {"HO-600", "CO-450"}
    assert all(f.support.supported and f.citation for f in a.findings)
    assert a.release_id == "R0001"
    assert a.unchecked_sources, "every answer says which sources were not checked"


def test_temperature_needs_region_and_accessory_before_it_is_stated(app: App) -> None:
    a = app.answerer.answer(TEMPERATURE_Q, UseContext())
    assert a.status is AnswerStatus.NEEDS_CONTEXT
    assert any(m.startswith("region") for m in a.missing_context)
    assert any("Compact Oven 450 has separate entries for Baking tray and Wire rack" in m for m in a.missing_context)
    only_region = app.answerer.answer(TEMPERATURE_Q, UseContext(region="EU"))
    assert only_region.status is AnswerStatus.NEEDS_CONTEXT
    assert len(only_region.missing_context) == 1


def test_full_context_joins_graph_and_passage(app: App) -> None:
    assert _temperatures(app, EU_WIRE_RACK) == {"HO-600": "200 °C", "CO-450": "210 °C"}
    a = app.answerer.answer(TEMPERATURE_Q, EU_WIRE_RACK)
    pa = next(f for f in a.findings if f.instruction.appliance_id == "HO-600")
    assert pa.citation is not None
    assert pa.citation.evidence.doc_version_id == "MAN-600@2"
    assert "F1: Preheat the oven for 10 minutes first." in pa.citation.quote
    assert _temperatures(app, UseContext(region="EU", accessory="baking TRAY")) == {"CO-450": "200 °C"}


def test_cook_time_is_reported_not_matched(app: App) -> None:
    a = app.answerer.answer(TEMPERATURE_Q, UseContext("EU", "Wire rack", "10 minutes"))
    assert a.status is AnswerStatus.ANSWERED
    assert any("not matched" in n for n in a.notes)


def test_other_region_has_no_extracted_assertion(app: App) -> None:
    a = app.answerer.answer(TEMPERATURE_Q, UseContext(region="US", accessory="Wire rack"))
    assert a.status is AnswerStatus.NO_EXTRACTED_ASSERTION
    assert "not evidence that the manual has no such instruction" in a.notes[0]
    assert "region US" in a.notes[0]


def test_empty_graph_result_offers_leads_not_an_answer(app: App) -> None:
    a = app.answerer.answer("Which appliances can cook Whole chicken in Rotisserie mode?", UseContext())
    assert a.status is AnswerStatus.NO_EXTRACTED_ASSERTION
    assert a.findings == ()
    assert [c.evidence.section for c in a.citations] == ["Recipes in testing"]
    assert any("leads for review" in n for n in a.notes)


def test_ambiguous_and_unknown_names_are_never_guessed(app: App) -> None:
    a = app.answerer.answer("Which appliances can cook Chicken in Convection mode?", UseContext())
    assert a.status is AnswerStatus.AMBIGUOUS_NAME
    assert a.candidates == {"Chicken": ("FOOD-CHICKEN-WINGS (Chicken wings)", "FOOD-WHOLE-CHICKEN (Whole chicken)")}
    u = app.answerer.answer("Which appliances can cook Chicken wings' OR 1=1 // in Convection mode?", UseContext())
    assert u.status is AnswerStatus.UNKNOWN_NAME


def test_held_rows_never_reach_answers(app: App) -> None:
    a = app.answerer.answer(
        "Which appliances can cook Toast in Grill mode, and at what temperature?", UseContext(region="EU")
    )
    assert a.status is AnswerStatus.ANSWERED
    assert {f.instruction.appliance_id for f in a.findings} == {"CO-450"}, (
        "the Air Fryer 300 row lost footnote F2 and is held"
    )


def test_what_does_it_say_is_scoped_to_the_appliances_manual(app: App) -> None:
    a = app.answerer.answer("What does the Home Oven 600 manual say about cleaning?", UseContext())
    assert a.status is AnswerStatus.ANSWERED
    assert {c.evidence.doc_version_id for c in a.citations} == {"MAN-600@2"}
    assert "damp cloth" in a.citations[0].quote
    none = app.answerer.answer("What does the Home Oven 600 manual say about cleaning?", UseContext(region="US"))
    assert none.status is AnswerStatus.NO_EXTRACTED_ASSERTION
    missing = app.answerer.answer("What does the Home Oven 600 manual say about zzz?", UseContext())
    assert missing.status is AnswerStatus.NO_EXTRACTED_ASSERTION
    unknown = app.answerer.answer("What does the Mystery Oven 9 manual say about cleaning?", UseContext())
    assert unknown.status is AnswerStatus.UNKNOWN_NAME


def test_unsupported_question_says_what_is_supported(app: App) -> None:
    a = app.answerer.answer("Is the Home Oven 600 good?", UseContext())
    assert a.status is AnswerStatus.UNSUPPORTED_QUESTION
    assert "Supported forms" in a.notes[0]


def test_unsupported_assertion_is_withheld_with_reasons(app: App) -> None:
    bad = app.releases.publish(V2, [StaleTemperatureFault("HO-600", "200")])
    assert not bad.validation.passed
    a = app.answerer.answer(TEMPERATURE_Q, EU_WIRE_RACK, bad.manifest.release_id)
    assert [f.instruction.appliance_id for f in a.withheld] == ["HO-600"]
    assert "does not state the temperature '200'" in a.withheld[0].support.failures[0]
    assert any("non-active release" in n for n in a.notes)
    only_ho = app.answerer.answer(TEMPERATURE_Q, UseContext("EU", "Wire rack"), bad.manifest.release_id)
    assert "HO-600" not in {f.instruction.appliance_id for f in only_ho.findings}


def test_all_assertions_unsupported_gives_withheld_status(memory_app: App) -> None:
    result = memory_app.releases.publish(V1, [StaleTemperatureFault("CO-450", "250")])
    rid = result.manifest.release_id
    a = memory_app.answerer.answer(
        "Which appliances can cook Chicken wings in Convection mode, and at what temperature?",
        UseContext("EU", "Wire rack"),
        rid,
    )
    assert {f.instruction.appliance_id for f in a.findings} == {"HO-600"}
    g = memory_app.answerer.answer("Which appliances can cook Toast in Grill mode?", UseContext(), rid)
    assert g.status is AnswerStatus.ANSWERED
    k = memory_app.releases.publish(V1, [StaleTemperatureFault("AF-300", "250")])
    e = memory_app.answerer.answer(
        "Which appliances can cook Whole chicken in Bake mode?", UseContext(), k.manifest.release_id
    )
    assert e.status is AnswerStatus.WITHHELD
    assert e.findings == ()


def test_no_release_or_unreadable_release_is_evidence_unavailable(memory_app: App) -> None:
    a = memory_app.answerer.answer(TEMPERATURE_Q, EU_WIRE_RACK)
    assert a.status is AnswerStatus.EVIDENCE_UNAVAILABLE
    assert memory_app.answerer.answer(TEMPERATURE_Q, EU_WIRE_RACK, "R0404").status is AnswerStatus.EVIDENCE_UNAVAILABLE
    memory_app.releases.publish(V1)
    # Simulate the passage store losing the pinned release: the answer refuses rather than mixing releases.
    store = memory_app.resettables[1]
    store.reset_all()
    b = memory_app.answerer.answer(TEMPERATURE_Q, EU_WIRE_RACK)
    assert b.status is AnswerStatus.EVIDENCE_UNAVAILABLE
    assert "passages" in b.notes[0]
