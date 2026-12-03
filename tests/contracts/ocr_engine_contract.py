"""Behavior every OCR engine must share: lines with a confidence and a box, or OcrUnavailableError, never a crash."""

from __future__ import annotations

import pytest

from kg_poc.docint.ocr.ports import OcrEngine, OcrLine, OcrUnavailableError


def check_ocr_engine_contract(engine: OcrEngine, png: bytes) -> list[OcrLine] | None:
    """Check the engine on one picture; return its lines, or None when it says it cannot read."""
    assert isinstance(engine.name, str)
    assert engine.name
    assert isinstance(engine.available(), bool)
    if not engine.available():
        # an engine that is not available says so the same way every time
        with pytest.raises(OcrUnavailableError):
            engine.read(png)
        return None
    try:
        lines = engine.read(png)
    except OcrUnavailableError:
        return None  # allowed: some engines only know they cannot read by trying
    for line in lines:
        assert isinstance(line, OcrLine)
        assert line.text.strip()
        assert 0.0 <= line.confidence <= 1.0
        left, top, right, bottom = line.box
        assert 0.0 <= left <= right <= 1.0
        assert 0.0 <= top <= bottom <= 1.0
    return lines
