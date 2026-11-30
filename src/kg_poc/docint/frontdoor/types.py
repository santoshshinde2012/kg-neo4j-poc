"""Find the true file type from the content. The extension is only a hint for plain-text families."""

from __future__ import annotations

import json
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

HEAD_BYTES = 8192
OLE = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
_ENCRYPTED_PACKAGE = "EncryptedPackage".encode("utf-16-le")
_LEGACY = {".doc": "doc", ".xls": "xls", ".ppt": "ppt"}
_ODF = {
    "application/vnd.oasis.opendocument.text": "odt",
    "application/vnd.oasis.opendocument.spreadsheet": "ods",
    "application/vnd.oasis.opendocument.presentation": "odp",
    "application/epub+zip": "epub",
}
_MAGIC: tuple[tuple[bytes, str], ...] = (
    (b"%PDF", "pdf"),
    (b"\x89PNG\r\n\x1a\n", "png"),
    (b"\xff\xd8\xff", "jpeg"),
    (b"GIF8", "gif"),
    (b"II*\x00", "tiff"),
    (b"MM\x00*", "tiff"),
    (b"BM", "bmp"),
    (b"{\\rtf", "rtf"),
)
_TEXT_BY_SUFFIX = {
    ".md": "markdown",
    ".markdown": "markdown",
    ".csv": "csv",
    ".tsv": "tsv",
    ".json": "json",
    ".xml": "xml",
    ".htm": "html",
    ".html": "html",
    ".txt": "text",
}


@dataclass(frozen=True, slots=True)
class DetectedType:
    """A file type found from content, with how sure the detector is."""

    name: str
    note: str = ""  # set when the extension disagrees with the content


class TypeDetector(Protocol):
    """Port for the type detector."""

    def detect(self, path: Path) -> DetectedType:
        """Detect the true type of the file from its content."""


def _decode(head: bytes) -> str | None:
    """Decode the first bytes as text, or return None when they are binary."""
    if head.startswith((b"\xff\xfe", b"\xfe\xff")):
        return head.decode("utf-16", errors="replace")
    if b"\x00" in head:
        return None
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            return head.decode(encoding)
        except UnicodeDecodeError:
            continue
    return None


def _zip_type(path: Path) -> str:
    """Return the type of a ZIP-based file, such as docx or xlsx."""
    try:
        with zipfile.ZipFile(path) as z:
            names = set(z.namelist())
            if "word/document.xml" in names:
                return "docx"
            if "xl/workbook.xml" in names:
                return "xlsx"
            if "ppt/presentation.xml" in names:
                return "pptx"
            if "mimetype" in names:
                return _ODF.get(z.read("mimetype").decode("ascii", errors="replace").strip(), "zip")
    except (zipfile.BadZipFile, OSError):
        return "unknown"
    return "zip"


class MagicTypeDetector:
    """Detects the true file type from the first bytes, not the file name."""

    def detect(self, path: Path) -> DetectedType:
        """Detect the true type of the file from its content."""
        with path.open("rb") as handle:
            head = handle.read(HEAD_BYTES)
        suffix = path.suffix.lower()
        found = self._by_content(path, head, suffix)
        claimed = _TEXT_BY_SUFFIX.get(suffix) or _LEGACY.get(suffix) or suffix.lstrip(".")
        same_family = {found, claimed} <= {"jpeg", "jpg"} or found == claimed
        text_family = found in {"text", "markdown", "csv", "tsv", "json", "xml", "html"}
        if not same_family and not (text_family and claimed in {"text", "markdown", "csv", "tsv"}) and suffix:
            return DetectedType(found, f"the extension says '{suffix}' but the content is {found}")
        return DetectedType(found)

    def _by_content(self, path: Path, head: bytes, suffix: str) -> str:
        """Detect the type from the file's first bytes."""
        return _binary_type(path, head, suffix) or _text_type(path, head, suffix)


def _binary_type(path: Path, head: bytes, suffix: str) -> str | None:
    """Return the type of a binary file from its signature, or None."""
    for magic, name in _MAGIC:
        if head.startswith(magic):
            return name
    if head.startswith(b"RIFF") and head[8:12] == b"WEBP":
        return "webp"
    if head.startswith(b"PK\x03\x04"):
        return _zip_type(path)
    if head.startswith(OLE):
        return "encrypted" if _ENCRYPTED_PACKAGE in head else _LEGACY.get(suffix, "ole")
    return None


def _text_type(path: Path, head: bytes, suffix: str) -> str:
    """Return the type of a text file from its content and suffix."""
    text = _decode(head)
    if text is None:
        return "unknown"
    lowered = text.lstrip().lower()
    if lowered.startswith(("<!doctype html", "<html")) or suffix in {".html", ".htm"}:
        return "html"
    if lowered.startswith("<?xml") or suffix == ".xml":
        return "xml"
    if suffix == ".json" or (lowered[:1] in {"{", "["} and _is_json(path)):
        return "json"
    return _TEXT_BY_SUFFIX.get(suffix, "text")


def _is_json(path: Path) -> bool:
    """Return whether the file parses as JSON."""
    try:
        if path.stat().st_size > 5_000_000:
            return False
        json.loads(path.read_text(encoding="utf-8-sig"))
    except (ValueError, OSError):
        return False
    return True
