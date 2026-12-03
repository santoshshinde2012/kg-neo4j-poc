"""Every faithfulness judge keeps the same contract, so any of them can stand in for another."""

from __future__ import annotations

import json
import urllib.error
from collections.abc import Callable
from typing import Any

import pytest

from kg_poc.adapters.docint.hhem_judge import HhemJudge, Scorer
from kg_poc.adapters.docint.ollama_judge import OllamaJudge
from kg_poc.config import Settings
from kg_poc.docint.qa.faithfulness import FaithfulnessJudge, LexicalJudge
from kg_poc.wiring.docint_qa import NAMED_JUDGES, judge_for
from tests.contracts.judge_contract import check_judge_contract


def _entailed(premise: str, claim: str) -> bool:
    """A perfect model for the fakes: the claim is supported when the evidence says it, numbers included."""
    return LexicalJudge(threshold=1.0).supported(claim, [premise])


def _oracle_post(url: str, body: dict[str, Any]) -> dict[str, object]:  # noqa: ARG001 - the Post signature
    prompt = str(body["prompt"])
    evidence, claim = prompt.split("\n\nEvidence:\n", 1)[1].rsplit("\n\nClaim: ", 1)
    return {"response": json.dumps({"supported": _entailed(evidence, claim)})}


def _down_post(url: str, body: dict[str, Any]) -> dict[str, object]:  # noqa: ARG001 - the Post signature
    raise urllib.error.URLError("connection refused")


def _oracle_scorer() -> Scorer:
    return lambda pairs: [1.0 if _entailed(p, h) else 0.0 for p, h in pairs]


def _missing_model() -> Scorer:
    raise ImportError("transformers")


def _failing_scorer() -> Scorer:
    def score(pairs: list[tuple[str, str]]) -> list[float]:  # noqa: ARG001 - the Scorer signature
        raise RuntimeError("out of memory")

    return score


JUDGES: dict[str, Callable[[], FaithfulnessJudge]] = {
    "lexical": LexicalJudge,
    "ollama": lambda: OllamaJudge("small", "http://ollama:11434", _oracle_post),
    "ollama, server down": lambda: OllamaJudge("small", "http://ollama:11434", _down_post),
    "hhem": lambda: HhemJudge(_oracle_scorer),
    "hhem, not installed": lambda: HhemJudge(_missing_model),
    "hhem, failing": lambda: HhemJudge(_failing_scorer),
}


@pytest.mark.parametrize("make", JUDGES.values(), ids=JUDGES.keys())
def test_every_judge_keeps_the_contract(make: Callable[[], FaithfulnessJudge]) -> None:
    check_judge_contract(make())


def test_no_evidence_never_calls_a_model() -> None:
    calls: list[int] = []

    def post(url: str, body: dict[str, Any]) -> dict[str, object]:  # noqa: ARG001 - the Post signature
        calls.append(1)
        return {"response": json.dumps({"supported": True})}

    def loader() -> Scorer:
        calls.append(1)
        return _oracle_scorer()

    assert OllamaJudge("small", "http://ollama:11434", post).supported("Anything.", []) is False
    assert HhemJudge(loader).supported("Anything.", []) is False
    assert calls == []


@pytest.mark.parametrize("name", sorted(NAMED_JUDGES))
def test_every_named_judge_is_chosen_by_its_name_in_any_case(name: str) -> None:
    for spelled in (name, name.upper()):
        judge = judge_for(Settings(judge_model=spelled))
        assert type(judge) is type(NAMED_JUDGES[name](Settings()))
