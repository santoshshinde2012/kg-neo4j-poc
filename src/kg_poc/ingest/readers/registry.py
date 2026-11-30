"""Reader registry (the strategy article).

Every format needs a declared reader; unknown formats are reported, not guessed.
"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

from kg_poc.ports import DocumentReader


class UnsupportedFormatError(Exception):
    """Raised for unsupported format."""

    def __init__(self, path: Path) -> None:
        """Create the unsupported format error."""
        super().__init__(f"no reader registered for '{path.suffix or path.name}'")
        self.path = path


class ReaderRegistry:
    """Chooses the reader for a file by its suffix."""

    def __init__(self, readers: Iterable[DocumentReader]) -> None:
        """Create the reader registry."""
        self._by_suffix: dict[str, DocumentReader] = {}
        for reader in readers:
            for suffix in reader.suffixes:
                if suffix in self._by_suffix:
                    raise ValueError(f"two readers claim '{suffix}'")
                self._by_suffix[suffix] = reader

    def reader_for(self, path: Path) -> DocumentReader:
        """Return the reader for a file."""
        reader = self._by_suffix.get(path.suffix.lower())
        if reader is None:
            raise UnsupportedFormatError(path)
        return reader

    @property
    def supported_suffixes(self) -> frozenset[str]:
        """Return every file suffix that has a reader."""
        return frozenset(self._by_suffix)
