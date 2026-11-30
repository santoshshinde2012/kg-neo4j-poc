"""Embedders. The default needs no network and gives the same vector on every machine."""

from __future__ import annotations

import hashlib
import itertools
import math
from functools import cached_property

from kg_poc.docint.ollama_http import Post, http_post
from kg_poc.docint.search.model import tokens


class HashingChunkEmbedder:
    """Feature hashing over words and word pairs, normalized.

    It matches shared words, not meaning; a real embedding model plugs in through the same interface.
    """

    def __init__(self, dimensions: int = 256) -> None:
        """Create the hashing chunk embedder."""
        self._dimensions = dimensions

    @property
    def name(self) -> str:
        """Saved on every chunk it embeds, so a change of model is visible and old vectors are not mixed in."""
        return f"hashing-{self._dimensions}"

    @property
    def dimensions(self) -> int:
        """Return the length of the embedding vectors."""
        return self._dimensions

    def embed(self, text: str) -> tuple[float, ...]:
        """Turn the text into an embedding vector."""
        vec = [0.0] * self._dimensions
        words = tokens(text)
        for feature in [*words, *(f"{a} {b}" for a, b in itertools.pairwise(words))]:
            digest = hashlib.sha256(feature.encode()).digest()
            vec[int.from_bytes(digest[:4], "big") % self._dimensions] += 1.0 if digest[4] % 2 == 0 else -1.0
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return tuple(v / norm for v in vec)


class OllamaChunkEmbedder:
    """An embedding model served by a local Ollama. Its vector size is learned from the first answer."""

    def __init__(self, url: str, model: str, post: Post = http_post) -> None:
        """Create the Ollama chunk embedder."""
        self._url = url.rstrip("/") + "/api/embeddings"
        self._model = model
        self._post = post

    @property
    def name(self) -> str:
        """Saved on every chunk it embeds, so a change of model is visible and old vectors are not mixed in."""
        return f"ollama:{self._model}"

    @cached_property
    def dimensions(self) -> int:
        """Return the length of the embedding vectors."""
        return len(self.embed("dimension probe"))

    def embed(self, text: str) -> tuple[float, ...]:
        """Turn the text into an embedding vector."""
        answer = self._post(self._url, {"model": self._model, "prompt": text})
        vector = answer.get("embedding")
        if not isinstance(vector, list) or not vector:
            raise ValueError(f"the embedding model '{self._model}' returned no vector")
        norm = math.sqrt(sum(float(v) ** 2 for v in vector)) or 1.0
        return tuple(float(v) / norm for v in vector)
