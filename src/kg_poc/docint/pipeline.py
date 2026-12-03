"""Build a corpus: front door, reader, then sections, chunks and artifacts. A failing file is reported, not dropped."""

from __future__ import annotations

import tempfile
from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Protocol

from kg_poc.docint.acl import AclReader
from kg_poc.docint.archive import ArchiveError
from kg_poc.docint.chunking import MAX_CHARS, DocumentParts, build_parts
from kg_poc.docint.contextual import ChunkContextualizer, situate
from kg_poc.docint.corpus import CorpusEntry, key_from
from kg_poc.docint.frontdoor import Intake
from kg_poc.docint.model import (
    Artifact,
    Block,
    BlockKind,
    Chunk,
    CorpusBuild,
    DocumentRecord,
    ReadResult,
    Rejected,
    ReviewItem,
    Section,
)
from kg_poc.docint.ports import ReadGuard
from kg_poc.docint.privacy.redaction import BlockRedactor
from kg_poc.docint.records import RecordFactory
from kg_poc.docint.registry import BlockReaderRegistry, UnsupportedFormatError
from kg_poc.docint.safety.injection import Suspect

MAX_ARCHIVE_DEPTH = 3


class FrontDoorPort(Protocol):
    """What the pipeline needs from the front door: look at one file and say whether it may go on."""

    def inspect(self, path: Path) -> Intake:
        """What the front door says about one file (hash, true type, notes, and why it would be stopped)."""


class ArchiveExpander(Protocol):
    """Port for the archive expander."""

    def expand(self, archive: Path, target: Path) -> list[Path]:
        """Unpack the archive into the target folder and return the files."""


class InstructionScan(Protocol):
    """Finds text that reads like an order to a system; such text is kept as data and flagged for review."""

    def scan(self, blocks: Sequence[Block]) -> list[Suspect]:
        """Scan the blocks for instruction-like text and return the suspects."""


class DocIntPipeline:
    """Front door, reader, then sections, chunks and artifacts.

    Every collaborator is passed in: this class only sequences them and keeps the books (what was read, what was
    rejected and why).
    """

    def __init__(
        self,
        readers: BlockReaderRegistry,
        *,
        front_door: FrontDoorPort,
        guard: ReadGuard,
        expander: ArchiveExpander,
        screen: InstructionScan,
        redactor: BlockRedactor,
        acl: AclReader,
        max_chars: int = MAX_CHARS,
        contextualizer: ChunkContextualizer | None = None,
    ) -> None:
        """Create the pipeline; a ``contextualizer`` adds a model-written note to each chunk's context line."""
        self._readers = readers
        self._front_door = front_door
        self._guard = guard
        self._expander = expander
        self._screen = screen
        self._redactor = redactor
        self._records = RecordFactory(acl)
        self._max_chars = max_chars
        self._contextualizer = contextualizer

    def inspect(self, path: Path) -> Intake:
        """What the front door says about one file (hash, true type, notes, and why it would be stopped)."""
        return self._front_door.inspect(path)

    def read_blocks(self, path: Path) -> tuple[str, ReadResult]:
        """Read one file into blocks without storing anything: the reader's name and what it found."""
        intake = self._front_door.inspect(path)
        if intake.stop_reason:
            raise UnsupportedFormatError(intake.stop_reason)
        reader = self._readers.reader_for(intake.doc_type)
        return reader.name, self._guard.run(reader, path)

    def build(self, entries: Sequence[CorpusEntry]) -> CorpusBuild:
        """Read every entry and build the corpus."""
        with tempfile.TemporaryDirectory(prefix="kgdoc-") as scratch:
            run = _Run(_Accumulator(), Path(scratch))
            for entry in entries:
                self._one(entry, run, 0)
        built = run.out.result()
        return situate(built, self._contextualizer) if self._contextualizer is not None else built

    def _one(self, entry: CorpusEntry, run: _Run, depth: int) -> None:
        """Process one corpus entry."""
        try:
            intake = self._front_door.inspect(entry.path)
        except OSError as exc:
            run.out.reject(entry.path, f"cannot open the file: {exc.__class__.__name__}", "front-door")
            return
        run.out.notes.extend(f"{entry.path.name}: {n}" for n in intake.notes)
        if intake.stop_reason:
            run.out.reject(entry.path, intake.stop_reason, "front-door")
        elif intake.sha256 in run.seen:
            run.out.reject(entry.path, f"duplicate of {run.seen[intake.sha256]}", "front-door")
        elif intake.doc_type == "zip":
            self._archive(entry, intake.sha256, run, depth)
        else:
            self._read(entry, intake.sha256, intake.doc_type, run)

    def _archive(self, entry: CorpusEntry, sha: str, run: _Run, depth: int) -> None:
        """Expand an archive and process the files inside it."""
        if depth >= MAX_ARCHIVE_DEPTH:
            run.out.reject(entry.path, f"archives nested more than {MAX_ARCHIVE_DEPTH} deep", "front-door")
            return
        target = run.scratch / f"a{len(run.seen)}-{depth}-{len(run.out.notes)}"
        target.mkdir()
        try:
            files = self._expander.expand(entry.path, target)
        except ArchiveError as exc:
            run.out.reject(entry.path, str(exc), "front-door")
            return
        run.seen[sha] = f"{entry.key}@{entry.version}"
        run.out.notes.append(f"{entry.path.name}: archive opened, {len(files)} inner file(s) go through the front door")
        parent = f"{entry.key}@{entry.version}"
        for inner in files:
            child = replace(
                entry,
                path=inner,
                key=f"{entry.key}/{key_from(inner.stem)}",
                title=inner.name,
                parent_id=parent,
                archive_sha=sha,
            )
            self._one(child, run, depth + 1)

    def _read(self, entry: CorpusEntry, sha: str, doc_type: str, run: _Run) -> None:
        """Read one file with the reader for its type."""
        try:
            reader = self._readers.reader_for(doc_type)
            result = self._guard.run(reader, entry.path)
        except UnsupportedFormatError as exc:
            run.out.reject(entry.path, str(exc), "reader")
            return
        except Exception as exc:  # noqa: BLE001 - a broken file is rejected with a reason, not the whole batch
            run.out.reject(entry.path, f"reader failed: {exc.__class__.__name__}: {exc}", "reader")
            return
        blocks = list(result.blocks)
        if not any(b.text.strip() or b.rows or b.points for b in blocks):
            reason = "; ".join(result.warnings) or "no readable content"
            run.out.reject(entry.path, reason, "reader")
            return
        blocks, masked = self._redactor.redact_blocks(blocks)
        if masked:
            found = ", ".join(f"{n} {kind}" for kind, n in sorted(masked.items()))
            run.out.notes.append(f"{entry.path.name}: masked {found} before indexing (the source file is unchanged)")
        title = entry.title or next((b.text for b in blocks if b.kind is BlockKind.HEADING), entry.key)
        record = self._records.create(entry, sha=sha, doc_type=doc_type, parser=reader.name, title=title, masked=masked)
        taken = next((d for d in run.out.documents if d.id == record.id), None)
        if taken is not None:
            reason = f"the id {record.id} is already used by {Path(taken.path).name}; rename the file or set a version"
            run.out.reject(entry.path, reason, "front-door")
            return
        parts = build_parts(record, _drop_title_heading(blocks, title), self._max_chars)
        run.seen[sha] = record.id
        suspects = [
            f"page {s.page} reads like an order to a system (kept as data): '{s.excerpt}'"
            for s in self._screen.scan(blocks)
        ]
        run.out.add(record, parts, [*result.warnings, *suspects])


def _drop_title_heading(blocks: list[Block], title: str) -> list[Block]:
    """The top heading that repeats the document title would only duplicate the first section."""
    if blocks and blocks[0].kind is BlockKind.HEADING and blocks[0].level == 1 and blocks[0].text == title:
        return blocks[1:]
    return blocks


@dataclass
class _Run:
    """State of one build: what was seen (for duplicates), what was found, and the scratch folder for archives."""

    out: _Accumulator
    scratch: Path
    seen: dict[str, str] = field(default_factory=dict)


class _Accumulator:
    """Collects the documents, parts and holds of one corpus build."""

    def __init__(self) -> None:
        """Create the accumulator."""
        self.documents: list[DocumentRecord] = []
        self.sections: list[Section] = []
        self.chunks: list[Chunk] = []
        self.artifacts: list[Artifact] = []
        self.rejected: list[Rejected] = []
        self.review: list[ReviewItem] = []
        self.notes: list[str] = []

    def reject(self, path: Path, reason: str, stage: str) -> None:
        """Record a file that was held back and why."""
        self.rejected.append(Rejected(str(path), reason, stage))

    def add(self, record: DocumentRecord, parts: DocumentParts, warnings: Sequence[str]) -> None:
        """Add a document's parts and warnings to the build."""
        self.documents.append(replace(record, metadata=(*record.metadata, *parts.metadata)))
        self.sections.extend(parts.sections)
        self.chunks.extend(parts.chunks)
        self.artifacts.extend(parts.artifacts)
        self.review.extend(ReviewItem(record.id, w) for w in warnings)

    def result(self) -> CorpusBuild:
        """Return the finished corpus build."""
        return CorpusBuild(
            tuple(self.documents),
            tuple(self.sections),
            tuple(self.chunks),
            tuple(self.artifacts),
            tuple(self.rejected),
            tuple(self.review),
            tuple(self.notes),
        )
