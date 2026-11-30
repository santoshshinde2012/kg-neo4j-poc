"""Writers turn evidence into claims that each cite evidence ids.

The checker removes what the evidence does not support, whichever writer produced it.
"""

from __future__ import annotations

import re
from collections.abc import Sequence

from kg_poc.docint.qa.model import Claim, Evidence
from kg_poc.docint.qa.terms import sentences, support, terms

MAX_CLAIMS = 4
_NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")


class ExtractiveWriter:
    """No model: each claim is a sentence of the evidence, picked for the question's words. It cannot invent."""

    def write(self, question: str, evidence: Evidence) -> list[Claim]:
        """Write cited claims from the evidence."""
        wanted = terms(question)
        claims: list[Claim] = []
        for item in evidence.items:
            if item.kind == "count_row":
                continue
            if item.kind == "count":
                rows = tuple(i.id for i in evidence.items if i.kind == "count_row")
                claims.append(Claim(item.text, (item.id, *rows)))
                continue
            if item.kind in {"chunk", "reference"}:
                best = max(sentences(item.text) or [""], key=lambda s: (support(wanted, s, evidence.weights), -len(s)))
                if support(wanted, best) == 0.0 and support(wanted, item.text, evidence.weights) == 0.0:
                    continue
                text = best
            else:
                text = item.text
            if text and all(c.text != text for c in claims):
                claims.append(Claim(text, (item.id,)))
            if len(claims) == MAX_CLAIMS:
                break
        return claims


class ClaimChecker:
    """A claim stays when it cites real evidence, its words are in it, and every number it states is in it."""

    def __init__(self, min_overlap: float = 0.6) -> None:
        """Create the claim checker."""
        self._min = min_overlap

    def check(self, claims: Sequence[Claim], evidence: Evidence) -> tuple[list[Claim], list[Claim]]:
        """(kept, removed). A claim stays only when the evidence it cites supports it."""
        by_id = {i.id: i.text for i in evidence.items}
        kept: list[Claim] = []
        removed: list[Claim] = []
        for claim in claims:
            cited = " ".join(by_id[i] for i in claim.evidence_ids if i in by_id)
            if cited and self._supported(claim.text, cited):
                kept.append(claim)
            else:
                removed.append(claim)
        return kept, removed

    def _supported(self, claim: str, cited: str) -> bool:
        """Return whether the cited evidence supports the claim."""
        words = terms(claim)
        if words and len(words & terms(cited)) / len(words) < self._min:
            return False
        shown = {n.replace(",", "") for n in _NUMBER.findall(cited)}
        return all(n.replace(",", "") in shown for n in _NUMBER.findall(claim))
