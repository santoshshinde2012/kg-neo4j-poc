"""A file is deleted: its sections, chunks and tables go; so do the mentions, entities and facts only it supported."""

from __future__ import annotations

from dataclasses import dataclass

from kg_poc.docint.graph.ports import GraphIntegrity, GraphReader
from kg_poc.docint.ops.audit import Auditor
from kg_poc.docint.ports import DocStore


@dataclass(frozen=True, slots=True)
class DeletionReport:
    doc_id: str
    removed: dict[str, int]


class DocumentNotFoundError(ValueError):
    pass


class DeletionService:
    def __init__(self, docs: DocStore, graph: GraphReader, integrity: GraphIntegrity, auditor: Auditor) -> None:
        self._docs = docs
        self._graph = graph
        self._integrity = integrity
        self._auditor = auditor

    def delete(self, doc_id: str, actor: str = "user") -> DeletionReport:
        if doc_id not in {d.id for d in self._docs.documents()}:
            raise DocumentNotFoundError(f"no document '{doc_id}'")
        before = self._counts()
        self._docs.delete_document(doc_id)
        self._integrity.prune()
        after = self._counts()
        removed = {k: before[k] - after.get(k, 0) for k in before if before[k] != after.get(k, 0)}
        self._auditor.log("delete", doc_id, actor=actor, removed=removed)
        return DeletionReport(doc_id, removed)

    def _counts(self) -> dict[str, int]:
        counts = {**self._docs.counts(), **self._graph.counts()}
        return {k: counts[k] for k in _TRACKED if k in counts}


_TRACKED = ("Document", "Section", "Chunk", "Table", "Figure", "Form", "Mention", "Entity", "Fact", "REFERS_TO")
