"""Every OCR engine keeps the same contract, so the page reader can stand in for plain OCR."""

from __future__ import annotations

import json
import urllib.error
from collections.abc import Callable
from typing import Any

import pytest

from kg_poc.adapters.docint.ollama_page_reader import OllamaPageReader
from kg_poc.docint.ocr.none import NoOcr
from kg_poc.docint.ocr.ports import OcrEngine, OcrLine
from kg_poc.wiring.docint_ingest import OCR_ENGINES
from tests.contracts.ocr_engine_contract import check_ocr_engine_contract

PNG = b"\x89PNG\r\n\x1a\n"
SEEN = [
    OcrLine("Orion Ltd supp1ies Sensor-Y", 0.71, (0.1, 0.1, 0.5, 0.15)),
    OcrLine("Price 4.5 per unit", 0.9, (0.1, 0.3, 0.4, 0.35)),
]


class ListedOcr:
    name = "listed"

    def available(self) -> bool:
        return True

    def read(self, png: bytes) -> list[OcrLine]:  # noqa: ARG002 - the port's signature
        return list(SEEN)


def _reply(url: str, body: dict[str, Any]) -> dict[str, object]:  # noqa: ARG001 - the Post signature
    return {"response": json.dumps({"lines": ["Orion Ltd supplies Sensor-Y", "Price 4.5 per unit"]})}


def _down(url: str, body: dict[str, Any]) -> dict[str, object]:  # noqa: ARG001 - the Post signature
    raise urllib.error.URLError("connection refused")


ENGINES: dict[str, Callable[[], OcrEngine]] = {
    "none": NoOcr,
    "page reader checked by OCR": lambda: OllamaPageReader("vlm", "http://ollama:11434", ListedOcr(), _reply),
    "page reader, model down": lambda: OllamaPageReader("vlm", "http://ollama:11434", ListedOcr(), _down),
    "page reader without OCR": lambda: OllamaPageReader("vlm", "http://ollama:11434", NoOcr(), _reply),
    "page reader, nothing works": lambda: OllamaPageReader("vlm", "http://ollama:11434", NoOcr(), _down),
}


@pytest.mark.parametrize("make", ENGINES.values(), ids=ENGINES.keys())
def test_every_engine_keeps_the_contract(make: Callable[[], OcrEngine]) -> None:
    check_ocr_engine_contract(make(), PNG)


def test_the_page_reader_returns_lines_wherever_plain_ocr_would() -> None:
    plain = check_ocr_engine_contract(ListedOcr(), PNG)
    for name in ("page reader checked by OCR", "page reader, model down"):
        read = check_ocr_engine_contract(ENGINES[name](), PNG)
        assert read
        assert plain
        assert len(read) == len(plain)


@pytest.mark.parametrize("name", sorted(OCR_ENGINES))
def test_every_installed_engine_names_itself_and_says_whether_it_can_run(name: str) -> None:
    engine = OCR_ENGINES[name]()
    assert engine.name
    assert isinstance(engine.available(), bool)
