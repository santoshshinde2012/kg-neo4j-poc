"""Build a corpus: front door, reader, then sections, chunks and artifacts. A failing file is reported, not dropped."""

from __future__ import annotations

import json
import re
import tempfile
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path

from kg_poc.docint.acl import AclReader, ManifestAcl
from kg_poc.docint.archive import ArchiveError, ZipExpander
from kg_poc.docint.chunking import MAX_CHARS, DocumentParts, build_parts
from kg_poc.docint.frontdoor import FrontDoor, Intake
from kg_poc.docint.guards import DirectGuard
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
from kg_poc.docint.ports import BlockReader, ReadGuard
from kg_poc.docint.privacy.redaction import BlockRedactor, NoRedaction
from kg_poc.docint.safety.injection import InstructionScreen

_KEY = re.compile(r"[^A-Za-z0-9]+")


@dataclass(frozen=True, slots=True)
class CorpusEntry:
    path: Path
    key: str
    title: str
    version: str = "1"
    valid_from: str | None = None
    valid_to: str | None = None
    parent_id: str | None = None
    archive_sha: str | None = None  # the sha256 of the archive this file came out of
    acl: tuple[str, ...] = ()  # the source's access rules, as the manifest states them (stored, not enforced)


class UnsupportedFormatError(Exception):
    """No reader is registered for this file type."""


_HINTS = {
    "doc": "legacy .doc needs conversion to .docx first; no converter is registered",
    "xls": "legacy .xls needs conversion to .xlsx first; no converter is registered",
    "ppt": "legacy .ppt needs conversion to .pptx first; no converter is registered",
    "ole": "legacy Office file needs conversion first; no converter is registered",
    "unknown": "the content is not a recognized document type",
}


class BlockReaderRegistry:
    """Readers by detected file type. Adding a type means registering a reader; this class does not change."""

    def __init__(self, readers: Iterable[BlockReader]) -> None:
        self._by_type: dict[str, BlockReader] = {}
        for reader in readers:
            for file_type in sorted(reader.file_types):
                if file_type in self._by_type:
                    raise ValueError(f"two readers claim '{file_type}'")
                self._by_type[file_type] = reader

    def reader_for(self, doc_type: str) -> BlockReader:
        reader = self._by_type.get(doc_type)
        if reader is None:
            raise UnsupportedFormatError(_HINTS.get(doc_type, f"no reader registered for '{doc_type}'"))
        return reader

    @property
    def file_types(self) -> frozenset[str]:
        return frozenset(self._by_type)


def entries_from_folder(folder: Path) -> list[CorpusEntry]:
    """Entries from ``manifest.json`` when present; files the manifest does not name get a default entry."""
    manifest = folder / "manifest.json"
    declared: dict[str, dict[str, str]] = {}
    if manifest.is_file():
        declared = {d["file"]: d for d in json.loads(manifest.read_text(encoding="utf-8"))["documents"]}
    entries: list[CorpusEntry] = []
    for path in sorted(p for p in folder.rglob("*") if p.is_file() and p.name != "manifest.json"):
        rel = path.relative_to(folder).as_posix()
        d = declared.get(rel, {})
        entries.append(
            CorpusEntry(
                path=path,
                key=d.get("key", _KEY.sub("-", path.stem).strip("-").upper()),
                title=d.get("title", path.stem.replace("-", " ").replace("_", " ").title()),
                version=str(d.get("version", "1")),
                valid_from=d.get("valid_from"),
                valid_to=d.get("valid_to"),
                acl=tuple(d.get("acl", ())),
            )
        )
    return entries


MAX_ARCHIVE_DEPTH = 3


class DocIntPipeline:
    """Front door, reader, then sections, chunks and artifacts. It depends on ports only."""

    def __init__(
        self,
        readers: BlockReaderRegistry,
        front_door: FrontDoor | None = None,
        guard: ReadGuard | None = None,
        expander: ZipExpander | None = None,
        *,
        max_chars: int = MAX_CHARS,
        redactor: BlockRedactor | None = None,
        acl: AclReader | None = None,
    ) -> None:
        self._readers = readers
        self._front_door = front_door or FrontDoor()
        self._guard = guard or DirectGuard()
        self._expander = expander or ZipExpander()
        self._max_chars = max_chars
        self._redactor: BlockRedactor = redactor or NoRedaction()
        self._acl: AclReader = acl or ManifestAcl()
        self._screen = InstructionScreen()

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
        with tempfile.TemporaryDirectory(prefix="kgdoc-") as scratch:
            run = _Run(_Accumulator(), Path(scratch))
            for entry in entries:
                self._one(entry, run, 0)
        return run.out.result()

    def _one(self, entry: CorpusEntry, run: _Run, depth: int) -> None:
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
                key=f"{entry.key}/{_KEY.sub('-', inner.stem).strip('-').upper()}",
                title=inner.name,
                parent_id=parent,
                archive_sha=sha,
            )
            self._one(child, run, depth + 1)

    def _read(self, entry: CorpusEntry, sha: str, doc_type: str, run: _Run) -> None:
        try:
            reader = self._readers.reader_for(doc_type)
            result = self._guard.run(reader, entry.path)
        except UnsupportedFormatError as exc:
            run.out.reject(entry.path, str(exc), "reader")
            return
        except Exception as exc:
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
        record = DocumentRecord(
            id=f"{entry.key}@{entry.version}",
            key=entry.key,
            title=title,
            path=str(entry.path),
            doc_type=doc_type,
            version=entry.version,
            sha256=sha,
            parser=reader.name,
            valid_from=entry.valid_from,
            valid_to=entry.valid_to,
            parent_id=entry.parent_id,
            metadata=(
                *(("acl", a) for a in self._acl.read(entry)),
                *((f"pii_masked:{kind}", str(n)) for kind, n in sorted(masked.items())),
                *([("archive_sha256", entry.archive_sha)] if entry.archive_sha else []),
            ),
        )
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
    def __init__(self) -> None:
        self.documents: list[DocumentRecord] = []
        self.sections: list[Section] = []
        self.chunks: list[Chunk] = []
        self.artifacts: list[Artifact] = []
        self.rejected: list[Rejected] = []
        self.review: list[ReviewItem] = []
        self.notes: list[str] = []

    def reject(self, path: Path, reason: str, stage: str) -> None:
        self.rejected.append(Rejected(str(path), reason, stage))

    def add(self, record: DocumentRecord, parts: DocumentParts, warnings: Sequence[str]) -> None:
        self.documents.append(replace(record, metadata=(*record.metadata, *parts.metadata)))
        self.sections.extend(parts.sections)
        self.chunks.extend(parts.chunks)
        self.artifacts.extend(parts.artifacts)
        self.review.extend(ReviewItem(record.id, w) for w in warnings)

    def result(self) -> CorpusBuild:
        return CorpusBuild(
            tuple(self.documents),
            tuple(self.sections),
            tuple(self.chunks),
            tuple(self.artifacts),
            tuple(self.rejected),
            tuple(self.review),
            tuple(self.notes),
        )
