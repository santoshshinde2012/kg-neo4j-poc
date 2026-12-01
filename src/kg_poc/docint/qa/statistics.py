"""How common each word is across the stored chunks, so a question word found everywhere counts for little."""

from __future__ import annotations

import math

from kg_poc.docint.access import Scope
from kg_poc.docint.ports import DocReader
from kg_poc.docint.qa.terms import terms


class CorpusStatistics:
    """Counts over the chunks the requester may read, on each question (a large corpus would use the index)."""

    def __init__(self, docs: DocReader) -> None:
        """Create the corpus statistics."""
        self._docs = docs

    def weights(self, question_terms: set[str], scope: Scope) -> dict[str, float]:
        """How much each word of the question tells documents apart: a word found everywhere counts little."""
        bags = [
            terms(c.text)
            for d in self._docs.documents()
            if scope.permits(d.id)
            for c in self._docs.chunks(d.id)
            if not c.hidden
        ]
        total = len(bags) or 1
        return {w: math.log(1 + total / (1 + sum(w in b for b in bags))) for w in question_terms}
