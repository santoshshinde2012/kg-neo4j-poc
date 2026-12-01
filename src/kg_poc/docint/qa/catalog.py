"""Turns chunks and artifacts into evidence items that know their document, version, page and section."""

from __future__ import annotations

from collections.abc import Iterable

from kg_poc.docint.access import Scope
from kg_poc.docint.model import Artifact, Chunk, DocumentRecord
from kg_poc.docint.ports import DocReader
from kg_poc.docint.qa.model import EvidenceItem


def section_title(context_line: str) -> str:
    """Return the section title from a where-am-I line."""
    return context_line.rsplit(">", maxsplit=1)[-1].rsplit("(page", maxsplit=1)[0].strip()


class DocCatalog:
    """The documents the requester may read, by id, read once per question. A document outside the scope is not here."""

    def __init__(self, docs: DocReader, as_of: str | None = None, scope: Scope | None = None) -> None:
        """Create the document catalog. Without a scope it holds nothing."""
        self._docs = docs
        scope = scope or Scope.nothing()
        self.documents = {d.id: d for d in docs.documents() if scope.permits(d.id)}
        self.valid = {d.id for d in docs.documents(as_of) if d.id in self.documents} if as_of else set(self.documents)

    def item_for_chunk(
        self, chunk: Chunk, *, kind: str = "chunk", text: str | None = None, score: float = 0.0
    ) -> EvidenceItem:
        """Build an evidence item from a chunk."""
        return _item(
            self.documents[chunk.doc_id],
            kind,
            text if text is not None else chunk.text,
            where=_Where(chunk.page, section_title(chunk.context_line), chunk.box, chunk.id),
            score=score,
            quality=chunk.quality,
        )

    def item_for_artifact(self, art: Artifact, text: str) -> EvidenceItem:
        """Build an evidence item from a table, figure or form."""
        where = _Where(art.page, "", art.box, art.chunk_id)
        return _item(self.documents[art.doc_id], "table", text, where=where, quality=art.quality)

    def chunks(self, doc_ids: Iterable[str]) -> dict[str, Chunk]:
        """Return the chunks of the documents by id."""
        return {c.id: c for d in doc_ids for c in self._docs.chunks(d)}


class _Where:
    """Where an evidence item sits in its document."""

    __slots__ = ("box", "chunk_id", "page", "section")

    def __init__(self, page: int, section: str, box: tuple[float, float, float, float] | None, chunk_id: str) -> None:
        """Create the where."""
        self.page, self.section, self.box, self.chunk_id = page, section, box, chunk_id


def _item(
    doc: DocumentRecord, kind: str, text: str, *, where: _Where, score: float = 0.0, quality: float | None = None
) -> EvidenceItem:
    """Build an evidence item with its source and quality."""
    return EvidenceItem(
        kind=kind,
        text=text,
        doc_id=doc.id,
        doc_title=doc.title,
        version=doc.version,
        valid_from=doc.valid_from,
        valid_to=doc.valid_to,
        page=where.page,
        section=where.section,
        box=where.box,
        chunk_id=where.chunk_id,
        score=score,
        quality=quality,
        doc_key=doc.key,
    )
