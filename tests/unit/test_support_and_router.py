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
        ({"temperature_text": "210", "temperature_value": 210.0}, "does not state the temperature '210'"),
        ({"unit": "°F"}, "does not state the unit"),
        ({"accessory": "Baking tray"}, "accessory 'Baking tray'"),
        ({"mode_mention": "Bake"}, "mode 'Bake'"),
        ({"qualifiers": (Qualifier("F2", "Other text."),)}, "qualifier F2"),
        ({"evidence": evidence(row=2)}, "evidence identity differs"),
    ],
)
def test_support_check_names_each_mismatch(change: dict[str, object], expected: str) -> None:
    result = PassageSupportChecker().check(instruction(**change), row_passage())
    assert not result.supported
    assert any(expected in f for f in result.failures), result.failures


def test_same_text_from_another_document_hash_is_not_support() -> None:
    other = EvidenceRef("MAN-T@1", "b" * 64, 2, "Cooking guide", 1)
    result = PassageSupportChecker().check(instruction(), row_passage(ev=other))
    assert not result.supported


def test_missing_passage_is_reported() -> None:
    result = PassageSupportChecker().check(instruction(), None)
    assert not result.supported
    assert result.passage_id is None


def test_router_recognizes_the_two_question_forms() -> None:
    r = PatternRouter()
    q = r.route("Which appliances can cook Chicken wings in Convection mode, and at what temperature?")
    assert (q.intent, q.food, q.mode, q.wants_temperature) == (
        Intent.WHICH_APPLIANCES,
        "Chicken wings",
        "Convection",
        True,
    )
    q = r.route("which appliance can cook toast in the grill")
    assert (q.intent, q.food, q.mode, q.wants_temperature) == (Intent.WHICH_APPLIANCES, "toast", "grill", False)
    q = r.route("Which appliances can cook Toast using Grill mode and at what setting")
    assert (q.mode, q.wants_temperature) == ("Grill", True)
    q = r.route("What does the Home Oven 600 manual say about cleaning?")
    assert (q.intent, q.appliance, q.topic) == (Intent.WHAT_DOES_IT_SAY, "Home Oven 600", "cleaning")
    q = r.route("What does the Air Fryer 300 user manual say about the basket?")
    assert (q.appliance, q.topic) == ("Air Fryer 300", "the basket")
    assert r.route("Is the Home Oven 600 safe?").intent is Intent.UNSUPPORTED
