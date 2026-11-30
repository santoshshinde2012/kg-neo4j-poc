"""The words of a question that carry meaning, so support can be measured the same way everywhere."""

from __future__ import annotations

import re
from collections.abc import Mapping

from kg_poc.docint.search.model import tokens

_FILLER_TEXT = """
do does did we our us you your i me my this that there these those any about tell give show can
could would should will have has had been being was were also than then them they their its if so
not no yes please much many long often get got into over under between per each every all some more
most such other say says said
"""
_FILLER = frozenset(_FILLER_TEXT.split())
_SENTENCE = re.compile(r"(?<=[.!?])\s+(?=[A-Z])|\n+")
_INITIAL = re.compile(r"\b[A-Z]\.$")
_ABBREVIATIONS = ("Inc.", "Ltd.", "Corp.", "Co.", "No.", "St.")


def stem(word: str) -> str:
    """Reduce a word to a simple stem."""
    if len(word) > 4 and word.endswith("ies"):
        return word[:-3] + "y"
    if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
        word = word[:-1]
    if len(word) > 6 and word.endswith("ment"):
        word = word[:-4]
    return word


def terms(text: str) -> set[str]:
    """Return the set of stemmed words in the text."""
    return {stem(t) for t in tokens(text) if t not in _FILLER}


def sentences(text: str) -> list[str]:
    """Sentences, without splitting after an abbreviation such as "Inc." or "Ltd."."""
    out: list[str] = []
    for piece in (p.strip() for p in _SENTENCE.split(text)):
        if not piece:
            continue
        if out and (out[-1].endswith(_ABBREVIATIONS) or _INITIAL.search(out[-1])):
            out[-1] = f"{out[-1]} {piece}"
        else:
            out.append(piece)
    return out


def support(question_terms: set[str], text: str, weights: Mapping[str, float] | None = None) -> float:
    """Share of the question's words found in the text. With weights, a rare word counts more than a common one."""
    if not question_terms:
        return 0.0
    found = question_terms & terms(text)
    if not weights:
        return len(found) / len(question_terms)
    total = sum(weights.get(w, 1.0) for w in question_terms)
    return sum(weights.get(w, 1.0) for w in found) / total if total else 0.0
