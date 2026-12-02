"""Wiring for the document intake: readers, front door checks, OCR, scanner, charts, redaction and the pipeline."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence

from kg_poc.adapters.docint.apple_vision import AppleVisionOcr
from kg_poc.adapters.docint.clamav import ClamAvScanner, clamav_ready
from kg_poc.adapters.docint.converters import LibreOfficeConverter, TextutilConverter
from kg_poc.adapters.docint.ollama_chart import OllamaVisionChart
from kg_poc.adapters.docint.ollama_context import OllamaContextualizer
from kg_poc.adapters.docint.ollama_page_reader import OllamaPageReader
from kg_poc.adapters.docint.process_guard import DirectGuard, ProcessGuard
from kg_poc.adapters.docint.tesseract import TesseractOcr
from kg_poc.config import Settings
from kg_poc.docint.acl import ChainedAcl, FileSystemAcl, ManifestAcl
from kg_poc.docint.archive import ZipExpander
from kg_poc.docint.charts.chain import ChartChain
from kg_poc.docint.charts.ocr_paired import OcrPairedChart
from kg_poc.docint.charts.ports import ChartInterpreter
from kg_poc.docint.contextual import ChunkContextualizer
from kg_poc.docint.frontdoor import (
    FrontDoor,
    IntakeCheck,
    MalwareSignatureCheck,
    PasswordProtectionCheck,
    SizeLimitCheck,
)
from kg_poc.docint.frontdoor.scanners import MalwareScanner, ScannerCheck, StubScanner
from kg_poc.docint.ocr.none import NoOcr
from kg_poc.docint.ocr.ports import OcrEngine
from kg_poc.docint.pdf.forms import FormExtractor
from kg_poc.docint.pdf.furniture import FurnitureExtractor
from kg_poc.docint.pdf.pictures import PictureExtractor, ScanExtractor
from kg_poc.docint.pdf.ports import ElementExtractor
from kg_poc.docint.pdf.reader import PdfBlockReader
from kg_poc.docint.pdf.tables import PdfTableExtractor
from kg_poc.docint.pdf.text import TextExtractor
from kg_poc.docint.pictures import PictureReader
from kg_poc.docint.pipeline import DocIntPipeline
from kg_poc.docint.ports import BlockReader, ReadGuard
from kg_poc.docint.privacy.redaction import (
    DEFAULT_PII_DETECTORS,
    BlockRedactor,
    NoRedaction,
    PatternRedactor,
    PiiDetector,
)
from kg_poc.docint.readers.csv_reader import DelimitedTableReader
from kg_poc.docint.readers.docx import DocxReader
from kg_poc.docint.readers.epub import EpubReader
from kg_poc.docint.readers.html import HtmlReader
from kg_poc.docint.readers.image import ImageReader
from kg_poc.docint.readers.legacy import Converter, legacy_readers
from kg_poc.docint.readers.markdown import MarkdownBlockReader
from kg_poc.docint.readers.odt import OdtReader
from kg_poc.docint.readers.pptx import PptxReader
from kg_poc.docint.readers.rtf import RtfReader
from kg_poc.docint.readers.structured import JsonReader, XmlReader
from kg_poc.docint.readers.text import TextBlockReader
from kg_poc.docint.readers.xlsx import XlsxReader
from kg_poc.docint.registry import BlockReaderRegistry
from kg_poc.docint.safety.injection import InstructionScreen

DEFAULT_BLOCK_READERS: tuple[Callable[[], BlockReader], ...] = (
    MarkdownBlockReader,
    TextBlockReader,
    DelimitedTableReader,
    JsonReader,
    XmlReader,
    HtmlReader,
    RtfReader,
    DocxReader,
    PptxReader,
    XlsxReader,
    OdtReader,
    EpubReader,
)


DEFAULT_INTAKE_CHECKS: tuple[Callable[[], IntakeCheck], ...] = (
    SizeLimitCheck,
    MalwareSignatureCheck,
    PasswordProtectionCheck,
)


# In the order auto tries them: Apple Vision first (it kept the decimal points in the sample chart where Tesseract
# read "4.5" as "45"), then Tesseract, which also runs on Linux.
OCR_ENGINES: dict[str, Callable[[], OcrEngine]] = {
    "apple-vision": AppleVisionOcr,
    "tesseract": TesseractOcr,
}


def ocr_for(settings: Settings) -> OcrEngine:
    """The engine named by KG_OCR, read through the KG_PAGE_VLM vision model when one is set (OCR checks it)."""
    engine = _plain_ocr(settings)
    if settings.page_vlm:
        return OllamaPageReader(settings.page_vlm, settings.ollama_url, engine)
    return engine


def _plain_ocr(settings: Settings) -> OcrEngine:
    """The engine named by KG_OCR; auto takes the first one that can run here (Apple Vision, Tesseract), or none."""
    if settings.ocr_engine in OCR_ENGINES:
        return OCR_ENGINES[settings.ocr_engine]()
    if settings.ocr_engine == "auto":
        for factory in OCR_ENGINES.values():
            engine = factory()
            if engine.available():
                return engine
    return NoOcr()


def scanner_for(settings: Settings) -> MalwareScanner | None:
    """ClamAV when it can scan (auto) or is demanded (clamav); the stub for tests; None keeps the signature check."""
    match settings.malware_scanner:
        case "clamav":
            return ClamAvScanner()
        case "stub":
            return StubScanner()
        case "auto" if clamav_ready():
            return ClamAvScanner()
    return None


def redactor_for(settings: Settings, names: Sequence[PiiDetector] = ()) -> BlockRedactor:
    """Choose the personal-data redactor named in the settings. Name detectors run after the pattern detectors."""
    if settings.pii == "off":
        return NoRedaction()
    return PatternRedactor([d() for d in DEFAULT_PII_DETECTORS], names)


def chart_interpreters_for(settings: Settings) -> list[ChartInterpreter]:
    """A vision model first when one is configured, then OCR pairing."""
    found: list[ChartInterpreter] = []
    if settings.vision_model:
        found.append(OllamaVisionChart(settings.ollama_url, settings.vision_model))
    found.append(OcrPairedChart())
    return found


def pdf_extractors(pictures: PictureReader) -> list[ElementExtractor]:
    """Order matters: what an extractor claims is not read again by the next one."""
    return [
        FurnitureExtractor(),
        ScanExtractor(pictures),
        PdfTableExtractor(),
        TextExtractor(),
        PictureExtractor(pictures),
        FormExtractor(),
    ]


def picture_readers(pictures: PictureReader) -> list[BlockReader]:
    """Build the picture readers for the available OCR and vision tools."""
    return [PdfBlockReader(pdf_extractors(pictures)), ImageReader(pictures)]


def build_docint_pipeline(
    readers: Iterable[BlockReader] | None = None,
    *,
    checks: Iterable[IntakeCheck] | None = None,
    guard: ReadGuard | None = None,
    ocr: OcrEngine | None = None,
    charts: Iterable[ChartInterpreter] | None = None,
    scanner: MalwareScanner | None = None,
    redactor: BlockRedactor | None = None,
    converters: Iterable[Converter] | None = None,
    contextualizer: ChunkContextualizer | None = None,
) -> DocIntPipeline:
    """The default corpus pipeline.

    Pass readers, front-door checks, a guard, an OCR engine or chart readers to swap a part; the rest stays.
    """
    pictures = PictureReader(ocr or NoOcr(), ChartChain(charts if charts is not None else [OcrPairedChart()]))
    if readers is None:
        modern = [r() for r in DEFAULT_BLOCK_READERS]
        found: Iterable[Converter] = (
            converters if converters is not None else [TextutilConverter(), LibreOfficeConverter()]
        )
        readers = [*modern, *picture_readers(pictures), *legacy_readers(modern, list(found))]
    return DocIntPipeline(
        BlockReaderRegistry(readers),
        front_door=FrontDoor(
            [
                *(checks if checks is not None else [c() for c in DEFAULT_INTAKE_CHECKS]),
                *([ScannerCheck(scanner)] if scanner is not None else []),
            ]
        ),
        guard=guard or DirectGuard(),
        expander=ZipExpander(),
        screen=InstructionScreen(),
        redactor=redactor or NoRedaction(),
        acl=source_acl(),
        contextualizer=contextualizer,
    )


def contextualizer_for(settings: Settings) -> ChunkContextualizer | None:
    """An Ollama model that writes chunk context when KG_CONTEXT_MODEL is set (cached under KG_STATE_DIR), else none."""
    if not settings.context_model:
        return None
    return OllamaContextualizer(settings.context_model, settings.ollama_url, settings.state_dir / "context-cache")


def source_acl() -> ChainedAcl:
    """How the source's access rules are read: the manifest's rules, plus the file's owner and mode as facts."""
    return ChainedAcl(ManifestAcl(), FileSystemAcl())


def read_guard_for(settings: Settings) -> ReadGuard:
    """Choose the read guard named in the settings."""
    return ProcessGuard() if settings.read_guard == "process" else DirectGuard()
