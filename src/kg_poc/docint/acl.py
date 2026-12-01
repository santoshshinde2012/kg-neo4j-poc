"""Capture of the source's access rules.

They are stored on the document as metadata. Nothing here decides who may see what; ``kg_poc.docint.access`` reads
these rules and enforces them on every question.
"""

from __future__ import annotations

import pwd
import stat
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from kg_poc.docint.corpus import CorpusEntry


class AclReader(Protocol):
    """Port for the ACL reader."""

    def read(self, entry: CorpusEntry) -> tuple[str, ...]:
        """Entries such as "group:procurement" or "fs-owner:alice", as the source states them."""
        ...


class ManifestAcl:
    """The rules a person wrote next to the file in manifest.json."""

    def read(self, entry: CorpusEntry) -> tuple[str, ...]:
        """Entries such as 'group:procurement' or 'fs-owner:alice', as the source states them."""
        return entry.acl


class FileSystemAcl:
    """Owner and permission bits of the file on disk, kept as facts about the source."""

    def read(self, entry: CorpusEntry) -> tuple[str, ...]:
        """Entries such as 'group:procurement' or 'fs-owner:alice', as the source states them."""
        info = entry.path.stat()
        try:
            owner = pwd.getpwuid(info.st_uid).pw_name
        except KeyError:
            owner = str(info.st_uid)
        return (f"fs-owner:{owner}", f"fs-mode:{stat.filemode(info.st_mode)}")


class ChainedAcl:
    """Reads source access rules by trying each reader in turn."""

    def __init__(self, *readers: AclReader) -> None:
        """Create the chained ACL."""
        self._readers = readers

    def read(self, entry: CorpusEntry) -> tuple[str, ...]:
        """Entries such as 'group:procurement' or 'fs-owner:alice', as the source states them."""
        seen: dict[str, None] = {}
        for r in self._readers:
            seen.update(dict.fromkeys(r.read(entry)))
        return tuple(seen)
