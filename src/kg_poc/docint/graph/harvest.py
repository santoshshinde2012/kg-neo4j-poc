"""Reading the chunks: extract, check, and turn what survives into mentions and facts, with the reasons for the rest."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from kg_poc.docint.graph.checker import LOW_CONFIDENCE, OntologyChecker
from kg_poc.docint.graph.model import Dropped, ExtractedRelation, ExtractionError, Fact, Mention
from kg_poc.docint.graph.ports import Extractor
from kg_poc.docint.graph.resolution.state import entity_id
from kg_poc.docint.model import Chunk


@dataclass(frozen=True, slots=True)
class Harvest:
    """The facts, mentions and problems collected from the chunks."""

    mentions: tuple[Mention, ...]
    facts: tuple[Fact, ...]
    dropped: tuple[Dropped, ...]


class ChunkHarvester:
    """Runs the extractor over every chunk and collects the checked facts and mentions."""

    def __init__(self, extractor: Extractor, checker: OntologyChecker) -> None:
        """Create the chunk harvester."""
        self._extractor = extractor
        self._checker = checker

    def harvest(self, chunks: Sequence[Chunk], run_id: str) -> Harvest:
        """Run the extractor over the chunks and collect facts and mentions."""
        mentions: list[Mention] = []
        facts: list[Fact] = []
        dropped: list[Dropped] = []
        for chunk in chunks:
            try:
                raw = self._extractor.extract(chunk.text, chunk.context_line)
            except ExtractionError as exc:
                dropped.append(Dropped("the whole chunk", f"extractor failed: {exc}", chunk.id))
                continue
            result, removed = self._checker.check(raw, chunk.id)
            dropped += removed
            mentions += [
                Mention(
                    id=f"{run_id}:{chunk.id}:{i}",
                    chunk_id=chunk.id,
                    doc_id=chunk.doc_id,
                    name=e.name.strip(),
                    label=e.label,
                    confidence=e.confidence,
                    sentence=e.sentence,
                    run_id=run_id,
                    extractor=self._extractor.name,
                    low_confidence=e.confidence < LOW_CONFIDENCE,
                    ids=e.ids,
                    entity_id=entity_id(e.label, e.name),
                )
                for i, e in enumerate(result.entities)
            ]
            facts += _facts(result.relations, chunk.id, chunk.doc_id, run_id, self._checker.ontology.version)
        return Harvest(tuple(mentions), tuple(facts), tuple(dropped))


def _facts(
    relations: Sequence[ExtractedRelation], chunk_id: str, doc_id: str, run_id: str, ontology_version: str
) -> list[Fact]:
    """Turn extracted relations into facts with their evidence."""
    facts: list[Fact] = []
    for r in relations:
        src = entity_id(r.source_label, r.source)
        dst = entity_id(r.target_label, r.target)
        facts.append(
            Fact(
                id=f"{run_id}:{chunk_id}:{r.type}:{src}>{dst}",
                source_id=src,
                target_id=dst,
                type=r.type,
                related_kind=r.related_kind,
                confidence=r.confidence,
                sentence=r.sentence,
                chunk_id=chunk_id,
                doc_id=doc_id,
                run_id=run_id,
                low_confidence=r.confidence < LOW_CONFIDENCE,
                ontology_version=ontology_version,
            )
        )
    return facts
