"""The checker: only what the ontology allows survives. Everything removed is listed with its reason."""

from __future__ import annotations

from kg_poc.docint.graph.model import Dropped, ExtractedEntity, ExtractedRelation, ExtractionResult
from kg_poc.docint.graph.ontology import Ontology

MIN_CONFIDENCE = 0.5  # below this a fact is left out; unknown stays unknown
LOW_CONFIDENCE = 0.7  # from here up a fact is trusted; between the two it is kept and marked
MAX_NAME = 80  # long text belongs in the chunk, not in a node name


class OntologyChecker:
    """Drops extracted entities and relations that break the ontology and says why."""

    def __init__(self, ontology: Ontology, min_confidence: float = MIN_CONFIDENCE) -> None:
        """Create the ontology checker."""
        self._ontology = ontology
        self._min = min_confidence

    @property
    def ontology(self) -> Ontology:
        """The ontology this checker enforces; its version is stamped on the facts that pass."""
        return self._ontology

    def check(self, result: ExtractionResult, chunk_id: str = "") -> tuple[ExtractionResult, list[Dropped]]:
        """Drop the entities and relations that break the ontology and report why."""
        dropped: list[Dropped] = []
        entities: dict[tuple[str, str], ExtractedEntity] = {}
        for e in result.entities:
            reason = self._entity_problem(e)
            if reason:
                dropped.append(Dropped(f"{e.label}: {e.name!r}", reason, chunk_id))
                continue
            key = (e.label, e.name.strip())
            if key not in entities or entities[key].confidence < e.confidence:
                entities[key] = e
        relations: list[ExtractedRelation] = []
        for r in result.relations:
            reason = self._relation_problem(r, entities)
            if reason:
                dropped.append(Dropped(f"{r.source} {r.type} {r.target}", reason, chunk_id))
            elif r not in relations:
                relations.append(r)
        return ExtractionResult(tuple(entities.values()), tuple(relations)), dropped

    def _entity_problem(self, e: ExtractedEntity) -> str:
        """Return the problem with an entity, or an empty string."""
        if not e.name.strip():
            return "empty name"
        if len(e.name) > MAX_NAME:
            return f"name longer than {MAX_NAME} characters (long text stays in the chunk)"
        if not self._ontology.has_class(e.label):
            return f"unknown class '{e.label}'"
        if e.confidence < self._min:
            return f"confidence {e.confidence:.2f} is below {self._min:.2f}; left out"
        return ""

    def _relation_problem(self, r: ExtractedRelation, entities: dict[tuple[str, str], ExtractedEntity]) -> str:
        """Return the problem with a relation, or an empty string."""
        rel = self._ontology.relation(r.type)
        if rel is None:
            return f"unknown relation '{r.type}'"
        if (r.source_label, r.source.strip()) not in entities or (r.target_label, r.target.strip()) not in entities:
            return "an endpoint is missing or was removed"
        if r.type == "RELATED_TO" and r.related_kind not in self._ontology.related_kinds:
            return f"RELATED_TO needs a type from the list, not '{r.related_kind}'"
        if not self._ontology.allows(r.type, r.source_label, r.target_label):
            reversed_ok = self._ontology.allows(r.type, r.target_label, r.source_label)
            return (
                "wrong direction"
                if reversed_ok
                else f"{r.source_label} to {r.target_label} is not allowed for {r.type}"
            )
        if r.confidence < self._min:
            return f"confidence {r.confidence:.2f} is below {self._min:.2f}; left out"
        return ""
