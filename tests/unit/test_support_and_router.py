from __future__ import annotations

import pytest

from kg_poc.answering.router import PatternRouter
from kg_poc.answering.support import PassageSupportChecker
from kg_poc.domain.model import EvidenceRef, Qualifier
from kg_poc.domain.questions import Intent
from tests.helpers import evidence, instruction, row_passage


def test_matching_passage_supports_the_assertion() -> None:
    result = PassageSupportChecker().check(instruction(), row_passage())
    assert result.supported
    assert result.failures == ()


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        ({"rate_text": "0.6", "rate_value": 0.6}, "does not state the rate '0.6'"),
        ({"unit": "kg/ha"}, "does not state the unit"),
        ({"method": "Soil drench"}, "method 'Soil drench'"),
        ({"pest_mention": "Pest F"}, "pest 'Pest F'"),
        ({"qualifiers": (Qualifier("F2", "Other text."),)}, "qualifier F2"),
        ({"evidence": evidence(row=2)}, "evidence identity differs"),
    ],
)
def test_support_check_names_each_mismatch(change: dict[str, object], expected: str) -> None:
    result = PassageSupportChecker().check(instruction(**change), row_passage())
    assert not result.supported
    assert any(expected in f for f in result.failures), result.failures


def test_same_text_from_another_document_hash_is_not_support() -> None:
    other = EvidenceRef("LBL-T@1", "b" * 64, 2, "Directions for use", 1)
    result = PassageSupportChecker().check(instruction(), row_passage(ev=other))
    assert not result.supported


def test_missing_passage_is_reported() -> None:
    result = PassageSupportChecker().check(instruction(), None)
    assert not result.supported
    assert result.passage_id is None


def test_router_recognizes_the_two_question_forms() -> None:
    r = PatternRouter()
    q = r.route("Which products are labeled for use on Crop B against Pest C, and at what rate?")
    assert (q.intent, q.crop, q.pest, q.wants_rate) == (Intent.WHICH_PRODUCTS, "Crop B", "Pest C", True)
    q = r.route("which product is labeled for crop b against pest c")
    assert (q.intent, q.wants_rate) == (Intent.WHICH_PRODUCTS, False)
    q = r.route("What does the Product A 250 SC label say about protective equipment?")
    assert (q.intent, q.product, q.topic) == (Intent.WHAT_DOES_IT_SAY, "Product A 250 SC", "protective equipment")
    british = r.route("Which products are label" + "led for Crop B against Pest C?")  # both spellings route
    assert (british.intent, british.crop) == (Intent.WHICH_PRODUCTS, "Crop B")
    assert r.route("Is Product A safe?").intent is Intent.UNSUPPORTED
