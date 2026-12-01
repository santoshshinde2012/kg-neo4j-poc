"""A small sentence-transformers model that runs on this machine."""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from functools import cached_property
from pathlib import Path
from typing import Protocol, cast


class TextEncoder(Protocol):
    """What the embedder needs from a sentence-transformers model."""

    def encode(self, sentences: str) -> Sequence[float]:
        """Return the embedding of one text."""

    def get_embedding_dimension(self) -> int | None:
        """Return the length of the embedding vectors."""


class SentenceTransformerEmbedder:
    """Embeds text with a local sentence-transformers model. The vectors are scaled to length one."""

    def __init__(self, load: Callable[[], TextEncoder], name: str) -> None:
        """Create the embedder. The model is loaded on first use, so commands that never embed start fast."""
        self._load = load
        self._name = name

    @classmethod
    def from_folder(cls, folder: Path, name: str) -> SentenceTransformerEmbedder:
        """Use the model in a folder that is already on disk; nothing is downloaded."""
        return cls(lambda: _load_model(folder), name)

    @cached_property
    def _encoder(self) -> TextEncoder:
        """The loaded model."""
        return self._load()

    @property
    def name(self) -> str:
        """Saved on every chunk it embeds, so a change of model is visible and old vectors are not mixed in."""
        return self._name

    @cached_property
    def dimensions(self) -> int:
        """Return the length of the embedding vectors."""
        size = self._encoder.get_embedding_dimension()
        return size if size else len(self.embed("dimension probe"))

    def embed(self, text: str) -> tuple[float, ...]:
        """Turn the text into an embedding vector."""
        vector = [float(v) for v in self._encoder.encode(text)]
        if not vector:
            raise ValueError(f"the embedding model '{self._name}' returned no vector")
        norm = math.sqrt(sum(v * v for v in vector)) or 1.0
        return tuple(v / norm for v in vector)


def _load_model(folder: Path) -> TextEncoder:
    """Load the sentence-transformers model from the folder."""
    from sentence_transformers import SentenceTransformer  # noqa: PLC0415 - heavy; only when the model is used

    return cast("TextEncoder", SentenceTransformer(str(folder), device="cpu"))
