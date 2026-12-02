"""Contextual chunks: a short, model-written note that places each chunk within its whole document.

Every chunk already starts with a "where am I" line (document title, section path, page), written by rules. Contextual
retrieval (Anthropic, 2024) goes one step further: a model reads the document and writes one or two sentences that
situate the chunk, and that note is indexed with it, for both keyword and vector search. The cost is one model call per
chunk at ingest, so results are cached by model, prompt version, document and chunk text.

This is optional. With no contextualizer (the default, ``KG_CONTEXT_MODEL`` empty) the build is returned unchanged, so
the offline corpus and its counts stay exactly the same.
"""

from __future__ import annotations

import re
from dataclasses import replace
from typing import Protocol

from kg_poc.docint.model import Chunk, CorpusBuild

SEPARATOR = " | context: "
MAX_CONTEXT_CHARS = 300
MAX_DOCUMENT_CHARS = 8000  # what a small local model is shown of the document


class ChunkContextualizer(Protocol):
    """Writes a short note that situates one chunk within its document, or an empty string."""

    @property
    def name(self) -> str:
        """Shown in the build notes."""
        ...

    def context(self, document: str, chunk: Chunk) -> str:
        """Return one or two sentences situating the chunk in the document, or "" when none could be written."""
        ...


def clean(note: str) -> str:
    """One line, no more than ``MAX_CONTEXT_CHARS`` characters, cut at a word."""
    flat = re.sub(r"\s+", " ", note).strip().strip('"')
    if len(flat) <= MAX_CONTEXT_CHARS:
        return flat
    return flat[:MAX_CONTEXT_CHARS].rsplit(" ", 1)[0].rstrip(",;:") + "..."


def _document_text(chunks: list[Chunk]) -> str:
    """The document as the model sees it: its chunks in order, cut to ``MAX_DOCUMENT_CHARS``."""
    return "\n".join(c.text for c in sorted(chunks, key=lambda c: c.order))[:MAX_DOCUMENT_CHARS]


def situate(build: CorpusBuild, contextualizer: ChunkContextualizer) -> CorpusBuild:
    """Add the model's note to the "where am I" line of every visible chunk, and say how many got one."""
    by_doc: dict[str, list[Chunk]] = {}
    for chunk in build.chunks:
        by_doc.setdefault(chunk.doc_id, []).append(chunk)
    documents = {doc_id: _document_text([c for c in chunks if not c.hidden]) for doc_id, chunks in by_doc.items()}
    out, added = [], 0
    for chunk in build.chunks:
        note = "" if chunk.hidden else clean(contextualizer.context(documents[chunk.doc_id], chunk))
        added += bool(note)
        out.append(replace(chunk, context_line=f"{chunk.context_line}{SEPARATOR}{note}") if note else chunk)
    summary = f"chunk context by {contextualizer.name}: added to {added} of {len(build.chunks)} chunks"
    return replace(build, chunks=tuple(out), notes=(*build.notes, summary))
