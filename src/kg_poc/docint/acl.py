"""Capture of the source's access rules. They are stored on the document as metadata and shown; nothing here decides
who may see what. Enforcement belongs to a separate access-control layer."""

from __future__ import annotations

import pwd
import stat
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from kg_poc.docint.pipeline import CorpusEntry


class AclReader(Protocol):
    def read(self, entry: CorpusEntry) -> tuple[str, ...]:
        """Entries such as "group:procurement" or "fs-owner:alice", as the source states them."""
        ...


class ManifestAcl:
    """The rules a person wrote next to the file in manifest.json."""

    def read(self, entry: CorpusEntry) -> tuple[str, ...]:
        return entry.acl


class FileSystemAcl:
    """Owner and permission bits of the file on disk, kept as facts about the source."""

    def read(self, entry: CorpusEntry) -> tuple[str, ...]:
        info = entry.path.stat()
        try:
            owner = pwd.getpwuid(info.st_uid).pw_name
        except KeyError:
            owner = str(info.st_uid)
        return (f"fs-owner:{owner}", f"fs-mode:{stat.filemode(info.st_mode)}")


class ChainedAcl:
    def __init__(self, *readers: AclReader) -> None:
        self._readers = readers

    def read(self, entry: CorpusEntry) -> tuple[str, ...]:
        seen: dict[str, None] = {}
        for r in self._readers:
            seen.update(dict.fromkeys(r.read(entry)))
        return tuple(seen)
