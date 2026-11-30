"""The document record: identity, version, dates, source access rules and what intake did to the text."""

from __future__ import annotations

from kg_poc.docint.acl import AclReader
from kg_poc.docint.corpus import CorpusEntry
from kg_poc.docint.model import DocumentRecord


class RecordFactory:
    """Builds the document record for a file from its entry, hash, type and title."""

    def __init__(self, acl: AclReader) -> None:
        """Create the record factory."""
        self._acl = acl

    def create(
        self, entry: CorpusEntry, *, sha: str, doc_type: str, parser: str, title: str, masked: dict[str, int]
    ) -> DocumentRecord:
        """Create the document record for an entry."""
        return DocumentRecord(
            id=f"{entry.key}@{entry.version}",
            key=entry.key,
            title=title,
            path=str(entry.path),
            doc_type=doc_type,
            version=entry.version,
            sha256=sha,
            parser=parser,
            valid_from=entry.valid_from,
            valid_to=entry.valid_to,
            parent_id=entry.parent_id,
            metadata=(
                *(("acl", a) for a in self._acl.read(entry)),
                *((f"pii_masked:{kind}", str(n)) for kind, n in sorted(masked.items())),
                *([("archive_sha256", entry.archive_sha)] if entry.archive_sha else []),
            ),
        )
