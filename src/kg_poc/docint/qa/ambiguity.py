"""Ask back when the question could mean more than one document.

Ask back, short, with two or three choices, when equally good hits come from different documents and the question
does not say which document it means.
"""

from __future__ import annotations

from kg_poc.docint.qa.model import Evidence
from kg_poc.docint.qa.terms import support, terms

MAX_CHOICES = 3
CLOSE = 0.05  # support values this near each other count as a tie


class DocumentAmbiguity:
    """Finds equally good hits from different documents and asks which one is meant."""

    def choices(self, question: str, evidence: Evidence) -> tuple[str, ...]:
        """Two or three ways to read the question, or nothing when it is clear enough."""
        wanted = terms(question)
        best: dict[str, tuple[float, str]] = {}
        for item in evidence.items[:6]:
            if item.kind != "chunk" or not item.doc_key:
                continue
            score = support(wanted, item.text, evidence.weights)
            if item.doc_key not in best or score > best[item.doc_key][0]:
                best[item.doc_key] = (score, item.doc_title)
        ranked = sorted(best.values(), key=lambda t: -t[0])
        if len(ranked) < 2 or ranked[0][0] < 0.34 or ranked[0][0] - ranked[1][0] > CLOSE:
            return ()
        if any(wanted & terms(title) for _, title in ranked):  # the question already names a document
            return ()
        return tuple(title for score, title in ranked[:MAX_CHOICES] if ranked[0][0] - score <= CLOSE)
