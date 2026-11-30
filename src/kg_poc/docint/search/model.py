"""What a search returns and how it can be narrowed."""

from __future__ import annotations

import re
from dataclasses import dataclass

from kg_poc.docint.model import Chunk

_TOKEN = re.compile(r"[a-z0-9]+(?:\.[0-9]+)?")
_STOPWORDS = frozenset(
    [
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "by",
        "does",
        "for",
        "from",
        "how",
        "in",
        "is",
        "it",
        "of",
        "on",
        "or",
        "the",
        "to",
        "what",
        "when",
        "which",
        "who",
        "with",
    ]
)


def tokens(text: str) -> list[str]:
    """Split text into lowercase words."""
    return [t for t in _TOKEN.findall(text.lower()) if t not in _STOPWORDS]


@dataclass(frozen=True, slots=True)
class SearchFilter:
    """Which chunks may be returned.

    ``doc_ids`` limits the search to document versions (for example the ones valid on a date); hidden chunks
    (comments, notes, tracked changes) are left out unless asked for.
    """

    doc_ids: frozenset[str] | None = None
    include_hidden: bool = False

    def allows(self, chunk: Chunk) -> bool:
        """Return whether the chunk passes the filter."""
        return (self.include_hidden or not chunk.hidden) and (self.doc_ids is None or chunk.doc_id in self.doc_ids)


@dataclass(frozen=True, slots=True)
class Hit:
    """One search result: a chunk, its score and how it was found."""

    chunk: Chunk
    score: float
    sources: tuple[tuple[str, int], ...] = ()  # (retriever, rank) pairs that found it, for fused results
