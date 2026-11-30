"""Join one graph assertion to its supporting passage. Shared by serving and by the release gate."""

from __future__ import annotations

from kg_poc.domain.answers import SupportResult
from kg_poc.domain.model import Passage, UseInstruction
from kg_poc.ports import PassageRetriever, SupportChecker


class EvidenceJoiner:
    """Joins an instruction with its appliance, manual and the passage that supports it."""

    def __init__(self, passages: PassageRetriever, support: SupportChecker, search_limit: int = 5) -> None:
        """Create the evidence joiner."""
        self._passages = passages
        self._support = support
        self._limit = search_limit

    def join(self, release_id: str, u: UseInstruction) -> tuple[SupportResult, Passage | None]:
        """Retrieve inside the assertion's own manual version and release, then check the passage supports it."""
        query = f"{u.food_mention} {u.mode_mention} {u.temperature_text} {u.unit} {u.accessory}"
        hits = self._passages.search(release_id, query, [u.evidence.doc_version_id], self._limit)
        passage = next((h.passage for h in hits if h.passage.passage_id == u.passage_id), None)
        return self._support.check(u, passage), passage
