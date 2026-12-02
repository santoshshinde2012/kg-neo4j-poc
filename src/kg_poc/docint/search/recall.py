"""How much the approximate vector index loses: recall at k against an exhaustive search of the same vectors.

A quantized HNSW index returns its nearest neighbors approximately. For each question the index's top k is compared
with the exact top k (every stored vector compared with the question); recall at k is the share of the exact top k the
index also returned. Run it after changing ``KG_VECTOR_QUANTIZATION``, the embedding model or the Neo4j version.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from kg_poc.docint.search.model import SearchFilter
from kg_poc.docint.search.ports import ChunkEmbedder, ChunkSearcher, ExactVectorSearch

DEFAULT_K = 5
DEFAULT_FLOOR = 0.9


@dataclass(frozen=True, slots=True)
class RecallRow:
    """Recall at k for one question."""

    question: str
    found: int  # how many of the exact top k the index returned
    expected: int  # the size of the exact top k (fewer than k when fewer chunks are embedded)

    @property
    def recall(self) -> float:
        """The share of the exact top k the index returned; 1.0 when there is nothing to find."""
        return self.found / self.expected if self.expected else 1.0


@dataclass(frozen=True, slots=True)
class RecallReport:
    """Recall at k over a set of questions, with the index settings it was measured on."""

    k: int
    config: Mapping[str, str]
    rows: tuple[RecallRow, ...]

    @property
    def mean(self) -> float:
        """The mean recall over the questions (1.0 for none)."""
        return sum(r.recall for r in self.rows) / len(self.rows) if self.rows else 1.0

    @property
    def lowest(self) -> float:
        """The lowest recall of any question (1.0 for none)."""
        return min((r.recall for r in self.rows), default=1.0)


class VectorRecall:
    """Measures the vector index against an exhaustive search over the same stored vectors."""

    def __init__(self, embedder: ChunkEmbedder, index: ChunkSearcher, exact: ExactVectorSearch) -> None:
        """Create the measurement from the question embedder, the index search and the exhaustive search."""
        self._embedder = embedder
        self._index = index
        self._exact = exact

    def measure(self, questions: Sequence[str], k: int = DEFAULT_K) -> RecallReport:
        """Recall at k for every question, over all embedded chunks."""
        if k < 1:
            raise ValueError("k must be at least 1")
        everything = SearchFilter()
        rows = []
        for question in questions:
            vector = self._embedder.embed(question)
            exact = {h.chunk.id for h in self._exact.exact_vector_hits(vector, k, everything)}
            approximate = {h.chunk.id for h in self._index.vector_hits(vector, k, everything)}
            rows.append(RecallRow(question, len(exact & approximate), len(exact)))
        return RecallReport(k, dict(self._exact.index_config()), tuple(rows))


def render(report: RecallReport, floor: float = DEFAULT_FLOOR) -> str:
    """The recall table: the index settings, each question below 1.0, the mean and the lowest, and the verdict."""
    lines = [
        "vector index: " + ", ".join(f"{key} {value}" for key, value in report.config.items()),
        f"recall at {report.k} against an exhaustive search, {len(report.rows)} questions",
    ]
    lines += [f"  {r.recall:.2f}  {r.found}/{r.expected}  {r.question}" for r in report.rows if r.recall < 1.0]
    verdict = "ok" if report.mean >= floor else "BELOW THE FLOOR"
    lines.append(f"mean {report.mean:.3f}, lowest {report.lowest:.3f}, floor {floor:.2f}: {verdict}")
    return "\n".join(lines)
