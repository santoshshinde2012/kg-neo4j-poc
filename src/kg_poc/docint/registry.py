"""Readers by detected file type, and the error for a type nobody reads."""

from __future__ import annotations

from collections.abc import Iterable

from kg_poc.docint.ports import BlockReader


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
        """Create the block reader registry."""
        self._by_type: dict[str, BlockReader] = {}
        for reader in readers:
            for file_type in sorted(reader.file_types):
                if file_type in self._by_type:
                    raise ValueError(f"two readers claim '{file_type}'")
                self._by_type[file_type] = reader

    def reader_for(self, doc_type: str) -> BlockReader:
        """Return the reader for a document type."""
        reader = self._by_type.get(doc_type)
        if reader is None:
            raise UnsupportedFormatError(_HINTS.get(doc_type, f"no reader registered for '{doc_type}'"))
        return reader

    @property
    def file_types(self) -> frozenset[str]:
        """The detected types this reader handles, such as ``docx`` or ``csv`` (see the front door)."""
        return frozenset(self._by_type)
