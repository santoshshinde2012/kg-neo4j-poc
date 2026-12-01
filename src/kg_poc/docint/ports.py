"""Ports of the document-intelligence layer. Each one is small, so an implementation only has to know its own job."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Protocol

from kg_poc.docint.model import Artifact, Chunk, CorpusBuild, DocumentRecord, ReadResult, Section


class BlockReader(Protocol):
    """Turns one kind of file into typed blocks. Register a reader to add a file type; nothing else changes."""

    @property
    def name(self) -> str:
        """Saved on every chunk it embeds, so a change of model is visible and old vectors are not mixed in."""

    @property
    def file_types(self) -> frozenset[str]:
        """The detected types this reader handles, such as ``docx`` or ``csv`` (see the front door)."""
        ...

    def read(self, path: Path) -> ReadResult:
        """Read the file into typed blocks."""


class ReadGuard(Protocol):
    """Runs a reader so that a broken or hostile file fails alone (time and memory limits)."""

    def run(self, reader: BlockReader, path: Path) -> ReadResult:
        """Run the reader on the file under this guard and return its result."""


class DocReader(Protocol):
    """Reads the corpus: documents, sections, chunks and artifacts. Search, answers and graphs need only this."""

    def documents(self, as_of: str | None = None) -> list[DocumentRecord]:
        """Document versions, or only those valid on ``as_of`` (an ISO date)."""
        ...

    def chunks(self, doc_id: str) -> list[Chunk]:
        """Chunks of one document in reading order."""
        ...

    def sections(self, doc_id: str) -> list[Section]:
        """Sections of one document in reading order."""
        ...

    def artifacts(self, doc_id: str) -> list[Artifact]:
        """Tables, figures and forms of one document, kept whole (the data behind a summary chunk)."""
        ...


class DocWriter(Protocol):
    """Changes the corpus: schema, publishing a build, deleting a document, recording embeddings and starting clean."""

    def ensure_schema(self) -> None:
        """Nothing to create in memory."""

    def write(self, build: CorpusBuild) -> None:
        """Publish a build. Writing the same documents again replaces them; it never duplicates."""
        ...

    def delete_document(self, doc_id: str) -> None:
        """Remove one document with its sections, chunks, tables, figures and forms."""
        ...

    def mark_embedded(self, model: str, chunk_ids: Sequence[str]) -> None:
        """Record which embedding model produced the vectors of these chunks."""
        ...

    def set_acl(self, doc_id: str, acl: Sequence[str]) -> None:
        """Replace one document's access rules, keeping the rest of its metadata. ``KeyError`` for an unknown id."""
        ...

    def reset_all(self) -> None:
        """Delete everything this store holds, so the next run starts clean."""


class DocInspector(Protocol):
    """Reports on the corpus: counts and integrity problems."""

    def counts(self) -> dict[str, int]:
        """Return the node and relationship counts by kind."""

    def next_links(self) -> int:
        """How many NEXT links exist (one fewer than the chunks, per document)."""
        ...

    def problems(self) -> list[str]:
        """Integrity problems. A chunk without a page or a section, a section without a document, and so on."""
        ...


class DocStore(DocReader, DocWriter, DocInspector, Protocol):
    """The whole corpus store. The in-memory and Neo4j implementations satisfy the same contract tests.

    Only the composition root and the service holder need the whole thing; every other class asks for the one
    narrow port it uses (``DocReader``, ``DocWriter`` or ``DocInspector``).
    """
