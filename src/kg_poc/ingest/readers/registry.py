"""Reader registry (the strategy article).

Every format needs a declared reader; unknown formats are reported, not guessed.
"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

from kg_poc.ports import DocumentReader


class UnsupportedFormatError(Exception):
    def __init__(self, path: Path) -> None:
        super().__init__(f"no reader registered for '{path.suffix or path.name}'")
        self.path = path


class ReaderRegistry:
    def __init__(self, readers: Iterable[DocumentReader]) -> None:
        self._by_suffix: dict[str, DocumentReader] = {}
        for reader in readers:
            for suffix in reader.suffixes:
                if suffix in self._by_suffix:
                    raise ValueError(f"two readers claim '{suffix}'")
                self._by_suffix[suffix] = reader

    def reader_for(self, path: Path) -> DocumentReader:
        reader = self._by_suffix.get(path.suffix.lower())
        if reader is None:
            raise UnsupportedFormatError(path)
        return reader

    @property
    def supported_suffixes(self) -> frozenset[str]:
        return frozenset(self._by_suffix)
