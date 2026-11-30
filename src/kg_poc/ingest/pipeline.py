"""The first-slice build (the hybrid design article).

Discover, extract pages, parse facts, consolidate, build two outputs.

The pipeline only orchestrates. Every step is an injected collaborator, so a model-backed extractor, an OCR reader
or a different resolver can be added without editing this class.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from kg_poc.domain.extraction import InstructionDraft, SettingsTable
from kg_poc.domain.model import (
    Entity,
    GraphBatch,
    HeldInstruction,
    IngestReport,
    Manual,
    Page,
    Passage,
    UnsupportedInput,
    UseInstruction,
)
from kg_poc.ingest.catalog import CatalogEntry, appliance_entities
from kg_poc.ingest.dataset import DatasetSource
from kg_poc.ingest.readers.registry import ReaderRegistry, UnsupportedFormatError
from kg_poc.ports import EntityResolver, PassageBuilder, TableConsolidator, TableExtractor


class DraftInterpreter(Protocol):
    """Port for the draft interpreter."""

    def interpret(self, doc: Manual, tables: Sequence[SettingsTable]) -> list[InstructionDraft]:
        """Turn table rows into instruction drafts."""


class CatalogAgreement(Protocol):
    """Port for the catalog agreement."""

    def check(self, entry: CatalogEntry, pages: Sequence[Page]) -> list[str]:
        """Return the problems when the pages disagree with the catalog."""


class DraftValidator(Protocol):
    """Port for the draft validator."""

    def validate(self, drafts: Sequence[InstructionDraft]) -> tuple[list[UseInstruction], list[HeldInstruction]]:
        """Check the drafts and keep only the valid instructions."""


@dataclass(frozen=True, slots=True)
class BuildResult:
    """What an ingest built: manuals, instructions, passages and problems."""

    dataset: str
    batch: GraphBatch
    passages: tuple[Passage, ...]
    report: IngestReport
    expected_documents: tuple[str, ...]


class IngestionPipeline:
    """Reads, extracts, validates and builds one dataset into release data."""

    def __init__(
        self,
        *,
        source: DatasetSource,
        agreement: CatalogAgreement,
        readers: ReaderRegistry,
        extractor: TableExtractor,
        consolidator: TableConsolidator,
        passage_builder: PassageBuilder,
        resolver_factory: Callable[[Iterable[Entity]], EntityResolver],
        interpreter_factory: Callable[[EntityResolver], DraftInterpreter],
        validator: DraftValidator,
    ) -> None:
        """Create the ingestion pipeline."""
        self._source = source
        self._agreement = agreement
        self._readers = readers
        self._extractor = extractor
        self._consolidator = consolidator
        self._passages = passage_builder
        self._resolver_factory = resolver_factory
        self._interpreter_factory = interpreter_factory
        self._validator = validator

    def build(self, dataset_dir: Path) -> BuildResult:
        """Build the release data from a dataset folder."""
        catalog = self._source.catalog(dataset_dir)
        entities = [*self._source.vocabulary(dataset_dir), *appliance_entities(catalog)]
        interpreter = self._interpreter_factory(self._resolver_factory(entities))
        acquirer = self._source.acquirer(dataset_dir)

        documents: list[Manual] = []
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
                unsupported.append(UnsupportedInput(doc.version_id, entry.manual_file, str(exc)))
                continue
            pages = reader.read(path)
            readers_used[doc.version_id] = reader.name
            empty = [p.number for p in pages if not p.text.strip()]
            if empty:
                warnings.append(f"{doc.version_id}: pages {empty} have no text layer (scan?); not read")
            warnings.extend(self._agreement.check(entry, pages))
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
            appliances=tuple(e.appliance for e in catalog),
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
        expected = tuple(f"{e.manual_id}@{e.manual_version}" for e in catalog)
        return BuildResult(dataset_dir.name, batch, tuple(passages), report, expected)
