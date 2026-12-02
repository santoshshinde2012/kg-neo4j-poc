"""Faithfulness of an answer: is every claim supported by the evidence it cites?

The answer checker already drops a claim whose quote is not in its evidence. This is the separate measurement that
evaluation reports (RAGAS calls it faithfulness): each claim is judged against the text of the evidence it cites, and
the answer's score is the share of its claims judged supported. A judge is a port: ``LexicalJudge`` is deterministic
and needs nothing installed (the offline fallback), and an Ollama-backed judge asks a local model, at temperature 0,
falling back to the lexical judge when the model's reply cannot be read.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from kg_poc.docint.qa.model import DocAnswer
from kg_poc.docint.qa.terms import terms

SUPPORTED = 0.8  # a lexical score at or above this counts as supported
_NUMBER = re.compile(r"\d+(?:[.,]\d+)?")


class FaithfulnessJudge(Protocol):
    """Judges whether one claim is supported by the evidence texts it cites."""

    @property
    def name(self) -> str:
        """Shown in the report, so a score always says which judge gave it."""
        ...

    def supported(self, claim: str, evidence: Sequence[str]) -> bool:
        """Return whether the evidence supports the claim."""
        ...


class LexicalJudge:
    """Deterministic judge: the claim's words must be in the evidence, and every number in it exactly.

    It cannot tell a paraphrase from a contradiction, so it is strict: a claim that rewords its evidence scores low.
    That suits the extractive writer, which quotes, and makes a model-written claim prove itself word by word.
    """

    name = "lexical"

    def __init__(self, threshold: float = SUPPORTED) -> None:
        """Create the judge; ``threshold`` is the share of the claim's words that must appear in the evidence."""
        self._threshold = threshold

    def score(self, claim: str, evidence: Sequence[str]) -> float:
        """The share of the claim's words found in the evidence; 0 when a number in the claim is not there."""
        source = " ".join(evidence)
        if any(n not in source for n in _NUMBER.findall(claim)):
            return 0.0
        words = terms(claim)
        if not words:
            return 1.0
        return len(words & terms(source)) / len(words)

    def supported(self, claim: str, evidence: Sequence[str]) -> bool:
        """Return whether enough of the claim's words, and all its numbers, are in the evidence."""
        return bool(evidence) and self.score(claim, evidence) >= self._threshold


@dataclass(frozen=True, slots=True)
class ClaimVerdict:
    """One claim and whether its cited evidence supports it."""

    claim: str
    supported: bool


@dataclass(frozen=True, slots=True)
class Faithfulness:
    """The verdict on every claim of one answer, and which judge gave it."""

    judge: str
    verdicts: tuple[ClaimVerdict, ...]

    @property
    def score(self) -> float | None:
        """The share of claims supported, or None for an answer with no claims (a decline, a count)."""
        if not self.verdicts:
            return None
        return sum(v.supported for v in self.verdicts) / len(self.verdicts)


def assess(answer: DocAnswer, judge: FaithfulnessJudge) -> Faithfulness:
    """Judge every claim of the answer against the text of the evidence it cites (uncited claims are unsupported)."""
    by_id = {item.id: item.text for item in answer.evidence}
    verdicts = []
    for claim in answer.claims:
        cited = [by_id[i] for i in claim.evidence_ids if i in by_id]
        verdicts.append(ClaimVerdict(claim.text, bool(cited) and judge.supported(claim.text, cited)))
    return Faithfulness(judge.name, tuple(verdicts))


def mean_score(results: Sequence[Faithfulness]) -> float | None:
    """The mean score over the answers that have claims, or None when none has."""
    scores = [s for s in (f.score for f in results) if s is not None]
    return sum(scores) / len(scores) if scores else None
