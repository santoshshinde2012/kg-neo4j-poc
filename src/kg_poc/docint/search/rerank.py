"""A re-rank step that needs no model.

A re-rank step that needs no model: it rewards chunks that contain the question's words, the exact phrase, and the
document and section named in the where-am-I line. A cross-encoder model would plug in through the same port.
"""

from __future__ import annotations

from collections.abc import Sequence

from kg_poc.docint.search.model import Hit, tokens


class OverlapReranker:
    """Reorders hits by word overlap, the exact phrase and the named section."""

    name = "overlap"

    def rerank(self, query: str, hits: Sequence[Hit]) -> list[Hit]:
        """Reorder the hits for the query."""
        wanted = set(tokens(query))
        if not wanted:
            return list(hits)
        phrase = " ".join(tokens(query))
        scored: list[tuple[float, int, Hit]] = []
        for position, hit in enumerate(hits):
            body = set(tokens(hit.chunk.text))
            where = set(tokens(hit.chunk.context_line))
            coverage = len(wanted & (body | where)) / len(wanted)
            in_where = len(wanted & where) / len(wanted)
            exact = 1.0 if phrase and phrase in " ".join(tokens(hit.chunk.indexed_text)) else 0.0
            prior = 1.0 / (1 + position)
            scored.append((0.5 * coverage + 0.2 * in_where + 0.2 * exact + 0.1 * prior, position, hit))
        scored.sort(key=lambda t: (-t[0], t[1], t[2].chunk.id))
        return [Hit(h.chunk, round(score, 6), h.sources) for score, _, h in scored]
