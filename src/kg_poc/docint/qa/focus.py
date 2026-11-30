"""When the question names a document ("the Globex contract"), keep the evidence that comes from that document."""

from __future__ import annotations

from kg_poc.docint.qa.model import Evidence
from kg_poc.docint.qa.terms import terms

_GENERIC = frozenset({"contract", "agreement", "policy", "document", "service", "register", "report"})
MIN_OVERLAP = 2


class TitleFocus:
    """Narrows evidence to the documents whose title the question names."""

    def narrow(self, question: str, evidence: Evidence) -> Evidence:
        """Narrow the evidence to the documents the question names."""
        wanted = terms(question)
        overlap: dict[str, int] = {}
        for item in evidence.items:
            if not item.doc_key:
                continue
            common = wanted & terms(item.doc_title)
            if len(common) >= MIN_OVERLAP and common - _GENERIC:
                overlap[item.doc_key] = len(common)
        if not overlap:
            return evidence
        best = max(overlap.values())
        named = {k for k, n in overlap.items() if n == best}
        kept = tuple(i for i in evidence.items if not i.doc_key or i.doc_key in named)
        if len(kept) == len(evidence.items):
            return evidence
        titles = sorted({i.doc_title for i in kept if i.doc_key in named})
        note = f"the question names {', '.join(titles)}, so only that document was used"
        return Evidence(kept, (*evidence.notes, note), evidence.searched, evidence.weights)
