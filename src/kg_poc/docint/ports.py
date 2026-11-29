"""Ports of the document-intelligence layer: a reader turns one file into typed blocks, a store keeps the corpus."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol

from kg_poc.docint.model import Block, Chunk, CorpusBuild, DocumentRecord


class BlockReader(Protocol):
    """Turns one file into typed blocks. One reader per format family; register another to add a format."""

    @property
    def name(self) -> str: ...

    @property
    def suffixes(self) -> frozenset[str]: ...

    def read(self, path: Path) -> list[Block]: ...


class DocStore(Protocol):
    """The corpus store. The in-memory and Neo4j implementations satisfy the same contract tests."""

    def ensure_schema(self) -> None: ...

    def write(self, build: CorpusBuild) -> None:
        """Publish a build. Writing the same documents again replaces them; it never duplicates."""
        ...

    def documents(self, as_of: str | None = None) -> list[DocumentRecord]:
        """Document versions, or only those valid on ``as_of`` (an ISO date)."""
        ...

    def chunks(self, doc_id: str) -> list[Chunk]:
        """Chunks of one document in reading order."""
        ...

    def counts(self) -> dict[str, int]: ...

    def next_links(self) -> int:
        """How many NEXT links exist (one fewer than the chunks, per document)."""
        ...

    def problems(self) -> list[str]:
        """Integrity problems. A chunk without a page or a section, a section without a document, and so on."""
        ...

    def reset_all(self) -> None: ...
