"""The answer workflow end to end on in-memory adapters: every status is reachable and explicit."""

from __future__ import annotations

import pytest

from kg_poc.composition import App
from kg_poc.domain.answers import AnswerStatus
from kg_poc.domain.questions import ApplicationContext
from kg_poc.release.faults import StaleRateFault
from tests.helpers import V1, V2

RATE_Q = "Which products are labeled for Crop B against Pest C, and at what rate?"
M1_FOLIAR = ApplicationContext(market="M1", method="Foliar spray")


@pytest.fixture
def app(memory_app: App) -> App:
    assert memory_app.releases.publish(V1).activated
    return memory_app


def _rates(app: App, ctx: ApplicationContext, release: str | None = None) -> dict[str, str]:
    answer = app.answerer.answer(RATE_Q, ctx, release)
    return {f.instruction.product_id: f"{f.instruction.rate_text} {f.instruction.unit}" for f in answer.findings}


def test_which_question_is_answered_from_the_graph_with_citations(app: App) -> None:
    a = app.answerer.answer("Which products are labeled for Crop B against Pest C?", ApplicationContext())
    assert a.status is AnswerStatus.ANSWERED
    assert {f.instruction.product_id for f in a.findings} == {"P-A", "P-D"}
    assert all(f.support.supported and f.citation for f in a.findings)
    assert a.release_id == "R0001"
    assert a.unchecked_sources, "every answer says which sources were not checked"


def test_rate_needs_market_and_method_before_it_is_stated(app: App) -> None:
    a = app.answerer.answer(RATE_Q, ApplicationContext())
    assert a.status is AnswerStatus.NEEDS_CONTEXT
    assert any(m.startswith("market") for m in a.missing_context)
    assert any("Product D 10 WG has separate entries for Foliar spray and Soil drench" in m for m in a.missing_context)
    only_market = app.answerer.answer(RATE_Q, ApplicationContext(market="M1"))
    assert only_market.status is AnswerStatus.NEEDS_CONTEXT
    assert len(only_market.missing_context) == 1


def test_full_context_joins_graph_and_passage(app: App) -> None:
    assert _rates(app, M1_FOLIAR) == {"P-A": "0.5 L/ha", "P-D": "0.2 kg/ha"}
    a = app.answerer.answer(RATE_Q, M1_FOLIAR)
    pa = next(f for f in a.findings if f.instruction.product_id == "P-A")
    assert pa.citation is not None
    assert pa.citation.evidence.doc_version_id == "LBL-A@2"
    assert "F1: Do not apply more than two times per season" in pa.citation.quote
    assert _rates(app, ApplicationContext(market="M1", method="soil DRENCH")) == {"P-D": "0.3 kg/ha"}


def test_timing_is_reported_not_matched(app: App) -> None:
    a = app.answerer.answer(RATE_Q, ApplicationContext("M1", "Foliar spray", "late season"))
    assert a.status is AnswerStatus.ANSWERED
    assert any("not matched" in n for n in a.notes)


def test_other_market_has_no_extracted_assertion(app: App) -> None:
    a = app.answerer.answer(RATE_Q, ApplicationContext(market="M2", method="Foliar spray"))
    assert a.status is AnswerStatus.NO_EXTRACTED_ASSERTION
    assert "not evidence that no labeled use exists" in a.notes[0]
    assert "market M2" in a.notes[0]


def test_empty_graph_result_offers_leads_not_an_answer(app: App) -> None:
    a = app.answerer.answer("Which products are labeled for Crop E against Pest Z?", ApplicationContext())
    assert a.status is AnswerStatus.NO_EXTRACTED_ASSERTION
    assert a.findings == ()
    assert [c.evidence.section for c in a.citations] == ["Field observations"]
    assert any("leads for review" in n for n in a.notes)


def test_ambiguous_and_unknown_names_are_never_guessed(app: App) -> None:
    a = app.answerer.answer("Which products are labeled for Group BE crop against Pest C?", ApplicationContext())
    assert a.status is AnswerStatus.AMBIGUOUS_NAME
    assert a.candidates == {"Group BE crop": ("CROP-B (Crop B)", "CROP-E (Crop E)")}
    u = app.answerer.answer("Which products are labeled for Crop B' OR 1=1 // against Pest C?", ApplicationContext())
    assert u.status is AnswerStatus.UNKNOWN_NAME


def test_held_rows_never_reach_answers(app: App) -> None:
    a = app.answerer.answer(
        "Which products are labeled for Crop G against Pest H, and at what rate?", ApplicationContext(market="M1")
    )
    assert a.status is AnswerStatus.ANSWERED
    assert {f.instruction.product_id for f in a.findings} == {"P-D"}, "Product K's row lost footnote F2 and is held"


def test_what_does_it_say_is_scoped_to_the_products_label(app: App) -> None:
    a = app.answerer.answer(
        "What does the Product A 250 SC label say about protective equipment?", ApplicationContext()
    )
    assert a.status is AnswerStatus.ANSWERED
    assert {c.evidence.doc_version_id for c in a.citations} == {"LBL-A@2"}
    assert "gloves" in a.citations[0].quote
    none = app.answerer.answer(
        "What does the Product A 250 SC label say about protective equipment?", ApplicationContext(market="M2")
    )
    assert none.status is AnswerStatus.NO_EXTRACTED_ASSERTION
    missing = app.answerer.answer("What does the Product A 250 SC label say about zzz?", ApplicationContext())
    assert missing.status is AnswerStatus.NO_EXTRACTED_ASSERTION
    unknown = app.answerer.answer("What does the Product Q label say about gloves?", ApplicationContext())
    assert unknown.status is AnswerStatus.UNKNOWN_NAME


def test_unsupported_question_says_what_is_supported(app: App) -> None:
    a = app.answerer.answer("Is Product A good?", ApplicationContext())
    assert a.status is AnswerStatus.UNSUPPORTED_QUESTION
    assert "Supported forms" in a.notes[0]


def test_unsupported_assertion_is_withheld_with_reasons(app: App) -> None:
    bad = app.releases.publish(V2, [StaleRateFault("P-A", "0.5")])
    assert not bad.validation.passed
    a = app.answerer.answer(RATE_Q, M1_FOLIAR, bad.manifest.release_id)
    assert [f.instruction.product_id for f in a.withheld] == ["P-A"]
    assert "does not state the rate '0.5'" in a.withheld[0].support.failures[0]
    assert any("non-active release" in n for n in a.notes)
    only_pa = app.answerer.answer(RATE_Q, ApplicationContext("M1", "Foliar spray"), bad.manifest.release_id)
    assert "P-A" not in {f.instruction.product_id for f in only_pa.findings}


def test_all_assertions_unsupported_gives_withheld_status(memory_app: App) -> None:
    result = memory_app.releases.publish(V1, [StaleRateFault("P-D", "0.9")])
    rid = result.manifest.release_id
    a = memory_app.answerer.answer(
        "Which products are labeled for Crop B against Pest C, and at what rate?",
        ApplicationContext("M1", "Foliar spray"),
        rid,
    )
    assert {f.instruction.product_id for f in a.findings} == {"P-A"}
    g = memory_app.answerer.answer("Which products are labeled for Crop G against Pest H?", ApplicationContext(), rid)
    assert g.status is AnswerStatus.ANSWERED
    k = memory_app.releases.publish(V1, [StaleRateFault("P-K", "0.9")])
    e = memory_app.answerer.answer(
        "Which products are labeled for Crop E against Pest F?", ApplicationContext(), k.manifest.release_id
    )
    assert e.status is AnswerStatus.WITHHELD
    assert e.findings == ()


def test_no_release_or_unreadable_release_is_evidence_unavailable(memory_app: App) -> None:
    a = memory_app.answerer.answer(RATE_Q, M1_FOLIAR)
    assert a.status is AnswerStatus.EVIDENCE_UNAVAILABLE
    assert memory_app.answerer.answer(RATE_Q, M1_FOLIAR, "R0404").status is AnswerStatus.EVIDENCE_UNAVAILABLE
    memory_app.releases.publish(V1)
    # Simulate the passage store losing the pinned release: the answer refuses rather than mixing releases.
    store = memory_app.resettables[1]
    store.reset_all()
    b = memory_app.answerer.answer(RATE_Q, M1_FOLIAR)
    assert b.status is AnswerStatus.EVIDENCE_UNAVAILABLE
    assert "passages" in b.notes[0]
