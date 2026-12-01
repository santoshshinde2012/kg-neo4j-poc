"""A small cross-encoder that reads the question and each passage together and scores how well they fit."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from functools import cached_property
from pathlib import Path
from typing import Protocol, cast

from kg_poc.docint.search.model import Hit


class PairScorer(Protocol):
    """What the re-ranker needs from a cross-encoder model."""

    def predict(self, pairs: list[tuple[str, str]]) -> Sequence[float]:
        """Return one relevance score per (question, passage) pair; higher is better."""


class CrossEncoderReranker:
    """Reorders hits by the score a cross-encoder gives each (question, passage) pair."""

    def __init__(self, load: Callable[[], PairScorer], name: str) -> None:
        """Create the re-ranker. The model is loaded on first use, so commands that never re-rank start fast."""
        self._load = load
        self._name = name

    @classmethod
    def from_folder(cls, folder: Path, name: str) -> CrossEncoderReranker:
        """Use the model in a folder that is already on disk; nothing is downloaded."""
        return cls(lambda: _load_model(folder), name)

    @cached_property
    def _scorer(self) -> PairScorer:
        """The loaded model."""
        return self._load()

    @property
    def name(self) -> str:
        """Saved on every chunk it embeds, so a change of model is visible and old vectors are not mixed in."""
        return self._name

    def rerank(self, query: str, hits: Sequence[Hit]) -> list[Hit]:
        """Reorder the hits for the query."""
        if not hits:
            return []
        scores = [float(s) for s in self._scorer.predict([(query, h.chunk.indexed_text) for h in hits])]
        ranked = sorted(zip(scores, range(len(hits)), hits, strict=True), key=lambda t: (-t[0], t[1], t[2].chunk.id))
        return [Hit(h.chunk, round(score, 6), h.sources) for score, _, h in ranked]


def _load_model(folder: Path) -> PairScorer:
    """Load the cross-encoder model from the folder."""
    from sentence_transformers import CrossEncoder  # noqa: PLC0415 - heavy; only when the model is used

    return cast("PairScorer", CrossEncoder(str(folder), device="cpu"))
