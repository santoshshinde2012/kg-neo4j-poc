"""The first-slice build (article 052): discover, extract pages, parse facts, consolidate, build two outputs.

The pipeline only orchestrates. Every step is an injected collaborator, so a model-backed extractor, an OCR reader
or a different resolver can be added without editing this class.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from kg_poc.domain.extraction import InstructionDraft, UseRateTable
from kg_poc.domain.model import (
    Entity,
    GraphBatch,
    HeldInstruction,
    IngestReport,
    LabelDocument,
    Page,
    Passage,
    UnsupportedInput,
    UseInstruction,
)
from kg_poc.ingest.acquire import LocalAcquirer
from kg_poc.ingest.catalog import CatalogEntry, load_catalog, load_vocabulary, product_entities
from kg_poc.ingest.readers.registry import ReaderRegistry, UnsupportedFormatError
from kg_poc.ports import EntityResolver, PassageBuilder, TableConsolidator, TableExtractor


class DraftInterpreter(Protocol):
    def interpret(self, doc: LabelDocument, tables: Sequence[UseRateTable]) -> list[InstructionDraft]: ...


class DraftValidator(Protocol):
    def validate(self, drafts: Sequence[InstructionDraft]) -> tuple[list[UseInstruction], list[HeldInstruction]]: ...


@dataclass(frozen=True, slots=True)
class BuildResult:
    dataset: str
    batch: GraphBatch
    passages: tuple[Passage, ...]
    report: IngestReport
    expected_documents: tuple[str, ...]


class IngestionPipeline:
    def __init__(
        self,
        *,
        readers: ReaderRegistry,
        extractor: TableExtractor,
        consolidator: TableConsolidator,
        passage_builder: PassageBuilder,
        resolver_factory: Callable[[Iterable[Entity]], EntityResolver],
        interpreter_factory: Callable[[EntityResolver], DraftInterpreter],
        validator: DraftValidator,
    ) -> None:
        self._readers = readers
        self._extractor = extractor
        self._consolidator = consolidator
        self._passages = passage_builder
        self._resolver_factory = resolver_factory
        self._interpreter_factory = interpreter_factory
        self._validator = validator

    def build(self, dataset_dir: Path) -> BuildResult:
        catalog = load_catalog(dataset_dir / "catalog.csv")
        vocabulary = load_vocabulary(dataset_dir / "vocabulary.json")
        entities = [*vocabulary, *product_entities(catalog)]
        interpreter = self._interpreter_factory(self._resolver_factory(entities))
        acquirer = LocalAcquirer(dataset_dir)

        documents: list[LabelDocument] = []
        passages: list[Passage] = []
        instructions: list[UseInstruction] = []
        held: list[HeldInstruction] = []
        read: list[str] = []
        unsupported: list[UnsupportedInput] = []
        warnings: list[str] = []
        readers_used: dict[str, str] = {}

        for entry in catalog:
            doc, path = acquirer.acquire(entry)
            try:
                reader = self._readers.reader_for(path)
            except UnsupportedFormatError as exc:
                unsupported.append(UnsupportedInput(doc.version_id, entry.label_file, str(exc)))
                continue
            pages = reader.read(path)
            readers_used[doc.version_id] = reader.name
            empty = [p.number for p in pages if not p.text.strip()]
            if empty:
                warnings.append(f"{doc.version_id}: pages {empty} have no text layer (scan?); not read")
            warnings.extend(self._catalog_agreement(entry, pages))
            tables, table_warnings = self._consolidator.consolidate(self._extractor.extract(doc, pages))
            warnings.extend(table_warnings)
            accepted, rejected = self._validator.validate(interpreter.interpret(doc, tables))
            documents.append(doc)
            read.append(doc.version_id)
            passages.extend(self._passages.build(doc, pages, tables))
            instructions.extend(accepted)
            held.extend(rejected)

        batch = GraphBatch(
            entities=tuple(entities),
            products=tuple(e.product for e in catalog),
            documents=tuple(documents),
            instructions=tuple(instructions),
        )
        report = IngestReport(
            documents_read=tuple(read),
            unsupported=tuple(unsupported),
            held_for_review=tuple(held),
            warnings=tuple(warnings),
            readers_used=readers_used,
        )
        expected = tuple(f"{e.label_doc_id}@{e.label_version}" for e in catalog)
        return BuildResult(dataset_dir.name, batch, tuple(passages), report, expected)

    @staticmethod
    def _catalog_agreement(entry: CatalogEntry, pages: Sequence[Page]) -> list[str]:
        """The catalog and the label can disagree. Keep both and say so; people decide which source wins."""
        for page in pages:
            for line in page.text.splitlines():
                if line.strip().lower().startswith("product:"):
                    on_label = line.split(":", 1)[1].strip()
                    if on_label != entry.product.name:
                        return [
                            f"{entry.label_doc_id}@{entry.label_version}: label names '{on_label}', catalog names "
                            f"'{entry.product.name}'; catalog identity used, label text kept as evidence"
                        ]
                    return []
        return [f"{entry.label_doc_id}@{entry.label_version}: no 'Product:' line found to compare with the catalog"]
