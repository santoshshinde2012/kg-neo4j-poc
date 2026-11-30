"""Deterministic local scorers: keyword (BM25-style) and embedding cosine with a hashing embedder.

Both run offline with no keys. A hosted embedding model can implement ``Embedder`` and plug into
``EmbeddingScorer`` without changes to the stores or the answerer.
"""

from __future__ import annotations

import hashlib
import itertools
import math
import re
from collections import Counter
from collections.abc import Sequence

from kg_poc.domain.model import Passage
from kg_poc.ports import Embedder, ScoredPassage

_TOKEN = re.compile(r"[a-z0-9]+(?:\.[0-9]+)?")
STOPWORDS = frozenset(
    {
        "a",
        "an",
        "and",
        "are",
        "at",
        "about",
        "does",
        "for",
        "in",
        "is",
        "it",
        "manual",
        "of",
        "on",
        "or",
        "say",
        "the",
        "to",
        "what",
        "which",
        "with",
    }
)


def tokens(text: str) -> list[str]:
    """Split text into lowercase words."""
    return [t for t in _TOKEN.findall(text.lower()) if t not in STOPWORDS]


class KeywordScorer:
    """Scores passages by the words they share with the query."""

    def __init__(self, k1: float = 1.2, b: float = 0.75) -> None:
        """Create the keyword scorer."""
        self._k1 = k1
        self._b = b

    def score(self, query: str, passages: Sequence[Passage]) -> list[ScoredPassage]:
        """Score the passages against the query, best first."""
        q = set(tokens(query))
        if not q or not passages:
            return []
        docs = [Counter(tokens(p.text)) for p in passages]
        avg = sum(sum(d.values()) for d in docs) / len(docs) or 1.0
        df = Counter(t for d in docs for t in set(d))
        n = len(docs)
        out: list[ScoredPassage] = []
        for passage, tf in zip(passages, docs, strict=True):
            length = sum(tf.values())
            s = 0.0
            for term in q:
                if tf[term]:
                    idf = math.log(1 + (n - df[term] + 0.5) / (df[term] + 0.5))
                    s += (
                        idf * tf[term] * (self._k1 + 1) / (tf[term] + self._k1 * (1 - self._b + self._b * length / avg))
                    )
            if s > 0:
                out.append(ScoredPassage(passage, round(s, 6)))
        return sorted(out, key=lambda sp: (-sp.score, sp.passage.passage_id))


class HashingEmbedder:
    """Feature hashing over word unigrams and bigrams, L2-normalized. Deterministic across runs and machines."""

    def __init__(self, dimensions: int = 256) -> None:
        """Create the hashing embedder."""
        self._dimensions = dimensions

    @property
    def dimensions(self) -> int:
        """Return the length of the embedding vectors."""
        return self._dimensions

    def embed(self, text: str) -> tuple[float, ...]:
        """Turn the text into an embedding vector."""
        vec = [0.0] * self._dimensions
        toks = tokens(text)
        for feature in [*toks, *(f"{a} {b}" for a, b in itertools.pairwise(toks))]:
            digest = hashlib.sha256(feature.encode()).digest()
            index = int.from_bytes(digest[:4], "big") % self._dimensions
            vec[index] += 1.0 if digest[4] % 2 == 0 else -1.0
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return tuple(v / norm for v in vec)


class EmbeddingScorer:
    """Scores passages by embedding similarity to the query."""

    def __init__(self, embedder: Embedder, min_score: float = 0.05) -> None:
        """Create the embedding scorer."""
        self._embedder = embedder
        self._min = min_score

    def score(self, query: str, passages: Sequence[Passage]) -> list[ScoredPassage]:
        """Score the passages against the query, best first."""
        q = self._embedder.embed(query)
        out = []
        for p in passages:
            s = sum(a * b for a, b in zip(q, self._embedder.embed(p.text), strict=True))
            if s >= self._min:
                out.append(ScoredPassage(p, round(s, 6)))
        return sorted(out, key=lambda sp: (-sp.score, sp.passage.passage_id))
