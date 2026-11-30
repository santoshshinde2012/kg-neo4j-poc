"""An embedding model served by a local Ollama."""

from __future__ import annotations

import math
from functools import cached_property

from kg_poc.adapters.docint.ollama_http import Post, http_post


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
