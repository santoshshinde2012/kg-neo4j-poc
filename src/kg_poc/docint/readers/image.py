"""Image files (PNG, JPEG, GIF): a page of text becomes paragraphs through OCR; anything else is a picture."""

from __future__ import annotations

import io
from pathlib import Path

from PIL import Image, UnidentifiedImageError

from kg_poc.docint.model import ReadResult
from kg_poc.docint.pictures import PictureReader


class ImageReader:
    """Reader for image files."""

    name = "image"
    file_types = frozenset({"png", "jpeg", "gif"})

    def __init__(self, pictures: PictureReader) -> None:
        """Create the image reader."""
        self._pictures = pictures

    def read(self, path: Path) -> ReadResult:
        """Read the file into typed blocks."""
        try:
            with Image.open(path) as image:
                buf = io.BytesIO()
                image.convert("RGB").save(buf, "PNG")
        except (UnidentifiedImageError, OSError) as exc:
            return ReadResult((), (f"the image could not be opened: {exc}",))
        blocks, warnings = self._pictures.image_file(buf.getvalue())
        return ReadResult(tuple(blocks), tuple(warnings))
