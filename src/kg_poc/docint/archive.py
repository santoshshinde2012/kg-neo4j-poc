"""Open archives safely. Each inner file goes back through the front door as a child of the archive."""

from __future__ import annotations

import zipfile
from pathlib import Path


class ArchiveError(Exception):
    """The archive is unsafe or too large to expand."""


class ZipExpander:
    """Expands a ZIP into a folder, refusing path tricks (zip slip), too many files and decompression bombs."""

    def __init__(self, max_files: int = 200, max_total_bytes: int = 200 * 1024 * 1024, max_ratio: int = 200) -> None:
        """Create the zip expander."""
        self._max_files = max_files
        self._max_total = max_total_bytes
        self._max_ratio = max_ratio

    def expand(self, archive: Path, target: Path) -> list[Path]:
        """Unpack the archive into the target folder and return the files."""
        try:
            z = zipfile.ZipFile(archive)
        except zipfile.BadZipFile as exc:
            raise ArchiveError(f"not a readable archive: {exc}") from exc
        with z:
            infos = [i for i in z.infolist() if not i.is_dir()]
            if len(infos) > self._max_files:
                raise ArchiveError(f"{len(infos)} files inside; the limit is {self._max_files}")
            total = sum(i.file_size for i in infos)
            packed = sum(i.compress_size for i in infos) or 1
            if total > self._max_total or total / packed > self._max_ratio:
                raise ArchiveError(f"expands to {total:,} bytes (ratio {total // packed}); refused as a possible bomb")
            out: list[Path] = []
            written = 0
            root = target.resolve()
            for info in infos:
                destination = (root / info.filename).resolve()
                if root not in destination.parents:
                    raise ArchiveError(f"entry '{info.filename}' points outside the archive folder")
                destination.parent.mkdir(parents=True, exist_ok=True)
                written += self._copy(z, info, destination, self._max_total - written)
                out.append(destination)
        return sorted(out)

    @staticmethod
    def _copy(z: zipfile.ZipFile, info: zipfile.ZipInfo, destination: Path, room: int) -> int:
        """Copy one entry, counting the bytes that really come out (a header can lie about the size)."""
        size = 0
        with z.open(info) as source, destination.open("wb") as sink:
            while chunk := source.read(1 << 16):
                size += len(chunk)
                if size > room:
                    raise ArchiveError(f"'{info.filename}' expands past the size limit; refused as a possible bomb")
                sink.write(chunk)
        return size
