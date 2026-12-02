"""The HHEM-2.1-Open faithfulness judge, with the model mocked: lazy loading, the threshold and the fallback."""

from __future__ import annotations

import pytest

from kg_poc.adapters.docint.hhem_judge import HhemJudge, Scorer
from kg_poc.config import Settings
from kg_poc.docint.qa.faithfulness import LexicalJudge
from kg_poc.wiring.docint_qa import judge_for

EVIDENCE = ["Orion Ltd supplies Sensor-Y to ABC Ltd under the 2024 agreement."]


def scorer_of(value: float, calls: list[list[tuple[str, str]]]) -> Scorer:
    def score(pairs: list[tuple[str, str]]) -> list[float]:
        calls.append(pairs)
        return [value for _ in pairs]

    return score


def test_the_model_loads_once_on_the_first_claim() -> None:
    loads: list[int] = []
    calls: list[list[tuple[str, str]]] = []

    def loader() -> Scorer:
        loads.append(1)
        return scorer_of(0.93, calls)

    judge = HhemJudge(loader)
    assert loads == []  # lazy: nothing is loaded until a claim is judged
    assert judge.supported("Orion Ltd supplies Sensor-Y.", EVIDENCE)
    assert judge.supported("Orion Ltd supplies Sensor-Y.", EVIDENCE)
    assert loads == [1]
    assert calls[0] == [(EVIDENCE[0], "Orion Ltd supplies Sensor-Y.")]  # premise first, then the claim
    assert (judge.name, judge.fallbacks) == ("hhem-2.1-open", 0)


@pytest.mark.parametrize(("value", "supported"), [(0.04, False), (0.49, False), (0.5, True), (0.9, True)])
def test_the_threshold_decides(value: float, supported: bool) -> None:
    assert HhemJudge(lambda: scorer_of(value, [])).supported("Globex supplies Sensor-Y.", EVIDENCE) is supported


def test_an_unavailable_model_falls_back_to_the_lexical_judge(caplog: pytest.LogCaptureFixture) -> None:
    def offline() -> Scorer:
        raise OSError("no cached copy and no network")

    judge = HhemJudge(offline)
    assert judge.supported("Orion Ltd supplies Sensor-Y to ABC Ltd.", EVIDENCE)  # lexical: every word is there
    assert not judge.supported("Globex supplies Sensor-Z.", EVIDENCE)
    assert judge.fallbacks == 2
    assert judge.name == "hhem-2.1-open (unavailable, lexical)"
    assert sum("could not be loaded" in r.message for r in caplog.records) == 1  # logged once, not per claim


def test_a_failing_claim_falls_back_for_that_claim_only() -> None:
    def flaky(pairs: list[tuple[str, str]]) -> list[float]:
        if "boom" in pairs[0][1]:
            raise RuntimeError("bad input")
        return [0.9]

    judge = HhemJudge(lambda: flaky)
    assert not judge.supported("boom", EVIDENCE)
    assert judge.supported("Orion Ltd supplies Sensor-Y.", EVIDENCE)
    assert judge.fallbacks == 1
    assert judge.name == "hhem-2.1-open"


def test_the_setting_picks_the_judge() -> None:
    assert isinstance(judge_for(Settings()), LexicalJudge)
    assert isinstance(judge_for(Settings(judge_model="HHEM")), HhemJudge)
    assert judge_for(Settings(judge_model="qwen3:4b")).name == "ollama:qwen3:4b"
