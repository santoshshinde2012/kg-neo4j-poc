"""EPUB: the pages in reading order (the spine), each read as HTML; one page per content file."""

from __future__ import annotations

import zipfile
from dataclasses import replace
from pathlib import Path, PurePosixPath

from kg_poc.docint.model import Block, ReadResult
from kg_poc.docint.readers.html import parse_html
from kg_poc.docint.readers.xmlsafe import Package, PackageError, attr, find_all, first


class EpubReader:
    """Reader for EPUB files."""

    name = "epub"
    file_types = frozenset({"epub"})

    def read(self, path: Path) -> ReadResult:
        """Read the file into typed blocks."""
        try:
            with zipfile.ZipFile(path) as z:
                return self._read(Package(z))
        except (PackageError, zipfile.BadZipFile, KeyError) as exc:
            return ReadResult((), (f"EPUB could not be read: {exc}",))

    @staticmethod
    def _read(package: Package) -> ReadResult:
        """Read the opened package into blocks."""
        root_file = first(package.xml("META-INF/container.xml"), "rootfile")
        if root_file is None:
            raise PackageError("no package file declared")
        opf_name = attr(root_file, "full-path")
        opf = package.xml(opf_name)
        manifest = {attr(i, "id"): attr(i, "href") for i in find_all(opf, "item")}
        base = PurePosixPath(opf_name).parent
        blocks: list[Block] = []
        for page, ref in enumerate(find_all(opf, "itemref"), 1):
            href = manifest.get(attr(ref, "idref"), "")
            name = str(base / href) if str(base) != "." else href
            if not href or not package.has(name):
                continue
            for b in parse_html(package.read(name).decode("utf-8", errors="replace")):
                blocks.append(replace(b, page=page))
        return ReadResult(tuple(blocks))
