"""Behavior every faithfulness judge must share (lexical, Ollama, HHEM), whether its model answers or not."""

from __future__ import annotations

from kg_poc.docint.qa.faithfulness import FaithfulnessJudge

EVIDENCE = ["Orion Ltd supplies Sensor-Y to ABC Ltd under the 2024 agreement."]
QUOTE = "Orion Ltd supplies Sensor-Y to ABC Ltd."
CONTRADICTION = "Orion Ltd supplies Sensor-Y to ABC Ltd under the 1999 agreement."


def check_judge_contract(judge: FaithfulnessJudge) -> None:
    # the report always says which judge gave a score
    assert isinstance(judge.name, str)
    assert judge.name
    # a claim quoted from its evidence is supported, a changed number is not, and no evidence supports nothing
    assert judge.supported(QUOTE, EVIDENCE) is True
    assert judge.supported(CONTRADICTION, EVIDENCE) is False
    assert judge.supported(QUOTE, []) is False
    # judging is repeatable: the same claim gets the same verdict
    assert judge.supported(QUOTE, EVIDENCE) is True
