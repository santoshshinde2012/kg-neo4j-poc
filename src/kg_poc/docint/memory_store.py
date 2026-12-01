"""In-memory corpus store. Same contract as the Neo4j store, used by unit tests and ``--offline``."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace

from kg_poc.docint.integrity import find_problems
from kg_poc.docint.model import Artifact, Chunk, CorpusBuild, DocumentRecord, Section


class InMemoryDocStore:
    """In-memory document store, for tests and the offline demo."""

    def __init__(self) -> None:
        """Create the in-memory document store."""
        self._docs: dict[str, DocumentRecord]
        self._sections: dict[str, Section]
        self._chunks: dict[str, Chunk]
        self._artifacts: dict[str, Artifact]
        self.reset_all()

    def ensure_schema(self) -> None:
        """Nothing to create in memory."""

    def _drop(self, doc_id: str) -> None:
        """Remove one document and everything derived from it."""
        self._docs.pop(doc_id, None)
        for store in (self._sections, self._chunks, self._artifacts):
            for key in [k for k, v in store.items() if v.doc_id == doc_id]:
                del store[key]

    def write(self, build: CorpusBuild) -> None:
        """Store everything in the build, replacing any earlier copy of the same documents."""
        for doc in build.documents:
            self._drop(doc.id)
            self._docs[doc.id] = doc
        self._sections.update({s.id: s for s in build.sections})
        self._chunks.update({c.id: c for c in build.chunks})
        self._artifacts.update({a.id: a for a in build.artifacts})

    def documents(self, as_of: str | None = None) -> list[DocumentRecord]:
        """Document versions, or only those valid on ``as_of`` (an ISO date)."""
        docs = sorted(self._docs.values(), key=lambda d: d.id)
        return [d for d in docs if as_of is None or d.is_valid_on(as_of)]

    def chunks(self, doc_id: str) -> list[Chunk]:
        """Chunks of one document in reading order."""
        return sorted((c for c in self._chunks.values() if c.doc_id == doc_id), key=lambda c: c.order)

    def sections(self, doc_id: str) -> list[Section]:
        """Sections of one document in reading order."""
        return sorted((s for s in self._sections.values() if s.doc_id == doc_id), key=lambda s: s.order)

    def artifacts(self, doc_id: str) -> list[Artifact]:
        """Tables, figures and forms of one document, kept whole (the data behind a summary chunk)."""
        return sorted((a for a in self._artifacts.values() if a.doc_id == doc_id), key=lambda a: a.id)

    def delete_document(self, doc_id: str) -> None:
        """Remove one document with its sections, chunks, tables, figures and forms."""
        self._drop(doc_id)

    def set_acl(self, doc_id: str, acl: Sequence[str]) -> None:
        """Replace one document's access rules, keeping the rest of its metadata."""
        doc = self._docs[doc_id]
        kept = tuple(m for m in doc.metadata if m[0] != "acl")
        self._docs[doc_id] = replace(doc, metadata=(*(("acl", a) for a in acl), *kept))

    def mark_embedded(self, model: str, chunk_ids: Sequence[str]) -> None:
        """Record which embedding model produced the vectors of these chunks."""
        for cid in chunk_ids:
            if cid in self._chunks:
                self._chunks[cid] = replace(self._chunks[cid], embedding_model=model)

    def counts(self) -> dict[str, int]:
        """Return the node and relationship counts by kind."""
        return {
            "Document": len(self._docs),
            "Section": len(self._sections),
            "Chunk": len(self._chunks),
            "Table": sum(a.kind == "Table" for a in self._artifacts.values()),
            "Figure": sum(a.kind == "Figure" for a in self._artifacts.values()),
            "Form": sum(a.kind == "Form" for a in self._artifacts.values()),
        }

    def next_links(self) -> int:
        """How many NEXT links exist (one fewer than the chunks, per document)."""
        return len(self._chunks) - len({c.doc_id for c in self._chunks.values()})

    def problems(self) -> list[str]:
        """Integrity problems. A chunk without a page or a section, a section without a document, and so on."""
        return find_problems(
            list(self._docs.values()),
            list(self._sections.values()),
            list(self._chunks.values()),
            list(self._artifacts.values()),
            self.next_links(),
        )

    def reset_all(self) -> None:
        """Delete everything this store holds, so the next run starts clean."""
        self._docs = {}
        self._sections = {}
        self._chunks = {}
        self._artifacts = {}
