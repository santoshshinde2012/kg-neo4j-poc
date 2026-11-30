"""Small helpers for reading the XML inside Office, OpenDocument and EPUB packages by local tag name."""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
import zipfile
from collections.abc import Iterator
from pathlib import PurePosixPath

_DTD = re.compile(rb"<!(DOCTYPE|ENTITY)", re.IGNORECASE)


class PackageError(Exception):
    """A part is missing or unsafe; the reader turns this into a review item."""


def parse_xml(data: bytes) -> ET.Element:
    """Parse XML with entity expansion disabled."""
    if _DTD.search(data[:4096]):
        raise PackageError("XML with a DTD or entity declaration is refused (entity expansion attacks)")
    try:
        return ET.fromstring(data)  # noqa: S314 - DTDs and entities are refused above
    except ET.ParseError as exc:
        raise PackageError(f"XML part is not well formed: {exc}") from exc


def local(tag: str) -> str:
    """Return a tag name without its namespace."""
    return tag.rsplit("}", 1)[-1]


def attr(el: ET.Element | None, name: str, default: str = "") -> str:
    """An attribute by local name, whatever its namespace; a missing element has none."""
    if el is None:
        return default
    for key, value in el.attrib.items():
        if local(key) == name:
            return value
    return default


def rel_id(el: ET.Element) -> str:
    """The relationship id (r:id) of an element, not its own numeric id."""
    for key, value in el.attrib.items():
        if key.endswith("}id") and "relationships" in key:
            return value
    return ""


def find_all(el: ET.Element, name: str) -> Iterator[ET.Element]:
    """Yield every descendant with this local name."""
    return (e for e in el.iter() if local(e.tag) == name)


def first(el: ET.Element, name: str) -> ET.Element | None:
    """Return the first descendant with this local name, or None."""
    return next(find_all(el, name), None)


def kids(el: ET.Element, name: str) -> list[ET.Element]:
    """Return the direct children with this local name."""
    return [c for c in el if local(c.tag) == name]


def text_of(el: ET.Element, *names: str) -> str:
    """The text of every descendant with one of these local names, in order."""
    wanted = set(names)
    return "".join(e.text or "" for e in el.iter() if local(e.tag) in wanted)


class Package:
    """A ZIP-based document: read parts by name, follow relationships, never trust a path."""

    def __init__(self, zf: zipfile.ZipFile) -> None:
        """Create the package."""
        self._zf = zf
        self._names = set(zf.namelist())

    def has(self, name: str) -> bool:
        """Return whether the package has this part."""
        return name in self._names

    def names(self) -> list[str]:
        """Return the names of all parts."""
        return sorted(self._names)

    def read(self, name: str) -> bytes:
        """Return the bytes of one part."""
        if name not in self._names:
            raise PackageError(f"part '{name}' is missing")
        with self._zf.open(name) as f:
            data = f.read(64 * 1024 * 1024 + 1)
        if len(data) > 64 * 1024 * 1024:
            raise PackageError(f"part '{name}' is larger than 64 MB")
        return data

    def xml(self, name: str) -> ET.Element:
        """Return one part parsed as XML."""
        return parse_xml(self.read(name))

    def relationships(self, part: str) -> dict[str, tuple[str, str]]:
        """Id to (type tail, resolved target) for the relationships of one part."""
        path = PurePosixPath(part)
        rels_name = str(path.parent / "_rels" / f"{path.name}.rels")
        if rels_name not in self._names:
            return {}
        out: dict[str, tuple[str, str]] = {}
        for rel in find_all(self.xml(rels_name), "Relationship"):
            target = attr(rel, "Target")
            if attr(rel, "TargetMode") == "External":
                continue
            resolved = str(PurePosixPath(target.lstrip("/"))) if target.startswith("/") else _join(path.parent, target)
            out[attr(rel, "Id")] = (attr(rel, "Type").rsplit("/", 1)[-1], resolved)
        return out


def _join(base: PurePosixPath, target: str) -> str:
    """Resolve a relationship target against its base path."""
    parts: list[str] = []
    for piece in [*base.parts, *PurePosixPath(target).parts]:
        if piece == "..":
            if parts:
                parts.pop()
        elif piece != ".":
            parts.append(piece)
    return "/".join(parts)
