"""Build a corpus: front door, reader, then sections, chunks and artifacts. A failing file is reported, not dropped."""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace
from pathlib import Path

from kg_poc.docint.chunking import MAX_CHARS, DocumentParts, build_parts
from kg_poc.docint.frontdoor import FrontDoor
from kg_poc.docint.model import (
    Artifact,
    Block,
    BlockKind,
    Chunk,
    CorpusBuild,
    DocumentRecord,
    Rejected,
    Section,
)
from kg_poc.docint.ports import BlockReader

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


class UnsupportedFormatError(Exception):
    """No reader is registered for this file type."""


class BlockReaderRegistry:
    def __init__(self, readers: Iterable[BlockReader]) -> None:
        self._by_suffix: dict[str, BlockReader] = {}
        for reader in readers:
            for suffix in reader.suffixes:
                if suffix in self._by_suffix:
                    raise ValueError(f"two readers claim '{suffix}'")
                self._by_suffix[suffix] = reader

    def reader_for(self, path: Path) -> BlockReader:
        reader = self._by_suffix.get(path.suffix.lower())
        if reader is None:
            raise UnsupportedFormatError(f"no reader registered for '{path.suffix or path.name}'")
        return reader

    @property
    def suffixes(self) -> frozenset[str]:
        return frozenset(self._by_suffix)


def entries_from_folder(folder: Path, suffixes: frozenset[str] | None = None) -> list[CorpusEntry]:
    """Entries from ``manifest.json`` when present; files the manifest does not name get a default entry."""
    manifest = folder / "manifest.json"
    declared: dict[str, dict[str, str]] = {}
    if manifest.is_file():
        declared = {d["file"]: d for d in json.loads(manifest.read_text(encoding="utf-8"))["documents"]}
    entries: list[CorpusEntry] = []
    for path in sorted(p for p in folder.rglob("*") if p.is_file() and p.name != "manifest.json"):
        rel = path.relative_to(folder).as_posix()
        if suffixes is not None and path.suffix.lower() not in suffixes and rel not in declared:
            continue
        d = declared.get(rel, {})
        entries.append(
            CorpusEntry(
                path=path,
                key=d.get("key", _KEY.sub("-", path.stem).strip("-").upper()),
                title=d.get("title", path.stem.replace("-", " ").replace("_", " ").title()),
                version=str(d.get("version", "1")),
                valid_from=d.get("valid_from"),
                valid_to=d.get("valid_to"),
            )
        )
    return entries


class DocIntPipeline:
    def __init__(
        self, readers: BlockReaderRegistry, front_door: FrontDoor | None = None, max_chars: int = MAX_CHARS
    ) -> None:
        self._readers = readers
        self._front_door = front_door or FrontDoor()
        self._max_chars = max_chars

    def build(self, entries: Sequence[CorpusEntry]) -> CorpusBuild:
        out = _Accumulator()
        seen: dict[str, str] = {}
        for entry in entries:
            self._one(entry, seen, out)
        return out.result()

    def _one(self, entry: CorpusEntry, seen: dict[str, str], out: _Accumulator) -> None:
        try:
            intake = self._front_door.inspect(entry.path)
        except OSError as exc:
            out.rejected.append(
                Rejected(str(entry.path), f"cannot open the file: {exc.__class__.__name__}", "front-door")
            )
            return
        if intake.sha256 in seen:
            out.rejected.append(Rejected(str(entry.path), f"duplicate of {seen[intake.sha256]}", "front-door"))
            return
        try:
            reader = self._readers.reader_for(entry.path)
            blocks = reader.read(entry.path)
        except UnsupportedFormatError as exc:
            out.rejected.append(Rejected(str(entry.path), str(exc), "reader"))
            return
        except Exception as exc:
            out.rejected.append(Rejected(str(entry.path), f"reader failed: {exc.__class__.__name__}: {exc}", "reader"))
            return
        if not any(b.text.strip() or b.rows for b in blocks):
            out.rejected.append(Rejected(str(entry.path), "no readable content", "reader"))
            return
        title = entry.title or next((b.text for b in blocks if b.kind is BlockKind.HEADING), entry.key)
        record = DocumentRecord(
            id=f"{entry.key}@{entry.version}",
            key=entry.key,
            title=title,
            path=str(entry.path),
            doc_type=intake.doc_type,
            version=entry.version,
            sha256=intake.sha256,
            parser=reader.name,
            valid_from=entry.valid_from,
            valid_to=entry.valid_to,
            parent_id=entry.parent_id,
        )
        parts = build_parts(record, _drop_title_heading(blocks, title), self._max_chars)
        seen[intake.sha256] = record.id
        out.add(record, parts)


def _drop_title_heading(blocks: list[Block], title: str) -> list[Block]:
    """The top heading that repeats the document title would only duplicate the first section."""
    if blocks and blocks[0].kind is BlockKind.HEADING and blocks[0].level == 1 and blocks[0].text == title:
        return blocks[1:]
    return blocks


class _Accumulator:
    def __init__(self) -> None:
        self.documents: list[DocumentRecord] = []
        self.sections: list[Section] = []
        self.chunks: list[Chunk] = []
        self.artifacts: list[Artifact] = []
        self.rejected: list[Rejected] = []

    def add(self, record: DocumentRecord, parts: DocumentParts) -> None:
        self.documents.append(replace(record, metadata=parts.metadata))
        self.sections.extend(parts.sections)
        self.chunks.extend(parts.chunks)
        self.artifacts.extend(parts.artifacts)

    def result(self) -> CorpusBuild:
        return CorpusBuild(
            tuple(self.documents),
            tuple(self.sections),
            tuple(self.chunks),
            tuple(self.artifacts),
            tuple(self.rejected),
        )
