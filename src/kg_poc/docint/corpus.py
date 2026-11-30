"""What goes into a build: one entry per file, from a folder and its optional ``manifest.json``."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

_KEY = re.compile(r"[^A-Za-z0-9]+")


def key_from(stem: str) -> str:
    """A document key from a file name: letters and digits, dashes between, upper case."""
    return _KEY.sub("-", stem).strip("-").upper()


@dataclass(frozen=True, slots=True)
class CorpusEntry:
    """One file to ingest, with its path and source details."""

    path: Path
    key: str
    title: str
    version: str = "1"
    valid_from: str | None = None
    valid_to: str | None = None
    parent_id: str | None = None
    archive_sha: str | None = None  # the sha256 of the archive this file came out of
    acl: tuple[str, ...] = ()  # the source's access rules, as the manifest states them (stored, not enforced)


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
                key=d.get("key", key_from(path.stem)),
                title=d.get("title", path.stem.replace("-", " ").replace("_", " ").title()),
                version=str(d.get("version", "1")),
                valid_from=d.get("valid_from"),
                valid_to=d.get("valid_to"),
                acl=tuple(d.get("acl", ())),
            )
        )
    return entries
