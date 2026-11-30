"""One retry when the first search finds nothing: the question reduced to its key words, with a few plain synonyms."""

from __future__ import annotations

from kg_poc.docint.qa.terms import terms

_SYNONYMS = {
    "cancel": "end",
    "cancellation": "termination",
    "pay": "payment",
    "paid": "payment",
    "vendor": "supplier",
    "cost": "price",
    "fee": "price",
    "deadline": "due",
    "refund": "credit",
    "terminate": "end",
}


class RuleRewriter:
    """Query rewriter that uses fixed rules."""

    def rewrite(self, question: str) -> str:
        """Rewrite the question into a clearer search query."""
        words = sorted(terms(question))
        return " ".join(dict.fromkeys(_SYNONYMS.get(w, w) for w in words))
