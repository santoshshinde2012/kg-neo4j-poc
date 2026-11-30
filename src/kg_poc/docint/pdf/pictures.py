"""Pictures on a page.

Pictures on a page: a whole-page picture without text is a scan (read with OCR); other pictures are figures, and a
chart picture gives its numbers when they can be read.
"""

from __future__ import annotations

from kg_poc.docint.model import Block
from kg_poc.docint.pdf.view import PageView, PictureRef
from kg_poc.docint.pictures import PictureReader

_SCAN_MIN_COVER = 0.6
_SCAN_MAX_CHARS = 20
_MIN_PIXELS = 48


def _cover(view: PageView, p: PictureRef) -> float:
    """Return the share of the page a picture covers."""
    return max(0.0, (p.right - p.left) * (p.bottom - p.top)) / ((view.width * view.height) or 1.0)


class ScanExtractor:
    """Decides per page, not per file: a page with almost no text layer and a picture that covers it is a scan."""

    name = "scan"

    def __init__(self, reader: PictureReader) -> None:
        """Create the scan extractor."""
        self._reader = reader

    def extract(self, view: PageView) -> list[Block]:
        """Extract this kind of block from one page view."""
        if view.text_chars > _SCAN_MAX_CHARS:
            return []
        scans = [p for p in view.pictures if _cover(view, p) >= _SCAN_MIN_COVER]
        if not scans:
            return []
        picture = max(scans, key=lambda p: _cover(view, p))
        view.claimed_pictures.add(picture.name)
        blocks, warnings = self._reader.scan(
            picture.data, view.number, view.box(picture.left, picture.top, picture.right, picture.bottom)
        )
        view.warnings.extend(warnings)
        return blocks


class PictureExtractor:
    """Extracts the pictures and figures on a PDF page."""

    name = "picture"

    def __init__(self, reader: PictureReader) -> None:
        """Create the picture extractor."""
        self._reader = reader

    def extract(self, view: PageView) -> list[Block]:
        """Extract this kind of block from one page view."""
        out: list[Block] = []
        for index, p in enumerate((p for p in view.pictures if p.name not in view.claimed_pictures), 1):
            if min(p.width_px, p.height_px) < _MIN_PIXELS:
                continue
            box = view.box(p.left, p.top, p.right, p.bottom)
            blocks, warnings = self._reader.picture(p.data, view.number, box, f"Picture {index} on page {view.number}")
            out.extend(blocks)
            view.warnings.extend(warnings)
        return out
