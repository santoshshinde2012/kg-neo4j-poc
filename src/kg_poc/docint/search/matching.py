"""Questions are embedded with the model the stored chunks were embedded with.

The indexer writes the name of its model on every chunk. A question embedded by another model lands in another space
(and often another number of dimensions), so a vector search would fail or return noise. ``IndexMatchedEmbedder``
reads the stored name and uses the configured embedder when it matches, else a known alternative of that name (for
example the offline hashing embedder when the index was built offline). When none matches, the configured embedder
is used and the vector store reports the mismatch with the command to run (``./run.sh docs index``).
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Sequence

from kg_poc.docint.ports import DocReader
from kg_poc.docint.search.ports import ChunkEmbedder

log = logging.getLogger(__name__)


def indexed_model(docs: DocReader) -> Callable[[], str]:
    """A function that returns the model name stored on the indexed chunks, or "" when nothing is indexed yet."""

    def read() -> str:
        for document in docs.documents():
            for chunk in docs.chunks(document.id):
                if chunk.embedding_model:
                    return chunk.embedding_model
        return ""

    return read


class IndexMatchedEmbedder:
    """A query embedder that follows the model of the stored index."""

    def __init__(
        self,
        preferred: ChunkEmbedder,
        alternatives: Sequence[ChunkEmbedder],
        indexed: Callable[[], str],
    ) -> None:
        """Create the embedder. ``preferred`` is the configured one; ``alternatives`` may serve an older index."""
        self._preferred = preferred
        self._alternatives = tuple(alternatives)
        self._indexed = indexed
        self._warned: set[str] = set()

    def chosen(self) -> ChunkEmbedder:
        """The embedder whose name matches the index; the preferred one when nothing is indexed or none matches."""
        model = self._indexed()
        if not model or model == self._preferred.name:
            return self._preferred
        for candidate in self._alternatives:
            if candidate.name == model:
                if model not in self._warned:
                    self._warned.add(model)
                    log.warning(
                        "the chunks were embedded with %s, not %s; questions use %s until ./run.sh docs index "
                        "embeds them again",
                        model,
                        self._preferred.name,
                        model,
                    )
                return candidate
        return self._preferred

    @property
    def name(self) -> str:
        """The name of the embedder in use."""
        return self.chosen().name

    @property
    def dimensions(self) -> int:
        """The length of the vectors of the embedder in use."""
        return self.chosen().dimensions

    def embed(self, text: str) -> tuple[float, ...]:
        """Embed the text with the embedder that matches the index."""
        return self.chosen().embed(text)
