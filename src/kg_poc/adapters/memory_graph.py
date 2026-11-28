"""In-memory graph store. A full, Liskov-safe implementation of the graph ports (used by unit tests and --offline)."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

from kg_poc.domain.model import Appliance, Entity, EntityKind, GraphBatch, Manual, UseInstruction
from kg_poc.domain.ontology import RELATIONSHIPS
from kg_poc.ingest.extract.text import normalize
from kg_poc.ports import GraphIntegrity


@dataclass
class _Release:
    entities: dict[tuple[EntityKind, str], Entity] = field(default_factory=dict)
    appliances: dict[str, Appliance] = field(default_factory=dict)
    documents: dict[str, Manual] = field(default_factory=dict)
    instructions: dict[str, UseInstruction] = field(default_factory=dict)
    aliases: dict[tuple[EntityKind, str], list[str]] = field(default_factory=lambda: defaultdict(list))


class InMemoryGraphStore:
    def __init__(self) -> None:
        self._releases: dict[str, _Release] = {}

    # GraphWriter
    def ensure_schema(self) -> None:
        return None

    def write(self, release_id: str, batch: GraphBatch) -> None:
        rel = _Release()
        for e in batch.entities:
            rel.entities[(e.kind, e.id)] = e
            for name in e.all_names():
                ids = rel.aliases[(e.kind, normalize(name))]
                if e.id not in ids:
                    ids.append(e.id)
        rel.appliances = {p.id: p for p in batch.appliances}
        rel.documents = {d.version_id: d for d in batch.documents}
        rel.instructions = {u.assertion_id: u for u in batch.instructions}
        self._releases[release_id] = rel

    def delete_release(self, release_id: str) -> None:
        self._releases.pop(release_id, None)

    def reset_all(self) -> None:
        self._releases.clear()

    # EntityLookup
    def has_release(self, release_id: str) -> bool:
        return release_id in self._releases

    def find_entities(self, release_id: str, kind: EntityKind, name: str) -> list[Entity]:
        rel = self._releases.get(release_id)
        if rel is None:
            return []
        return [rel.entities[(kind, i)] for i in sorted(rel.aliases.get((kind, normalize(name)), []))]

    def appliance_name(self, release_id: str, appliance_id: str) -> str | None:
        rel = self._releases.get(release_id)
        appliance = rel.appliances.get(appliance_id) if rel else None
        return appliance.name if appliance else None

    # GuidanceQuery
    def find_guidance(self, release_id: str, food_id: str, mode_id: str, region: str | None) -> list[UseInstruction]:
        rel = self._releases.get(release_id)
        if rel is None:
            return []
        found = [
            u
            for u in rel.instructions.values()
            if u.food_id == food_id
            and u.mode_id == mode_id
            and (region is None or u.region == region)
            and self._complete(rel, u)
        ]
        return sorted(found, key=_order)

    def manuals_for_appliance(self, release_id: str, appliance_id: str) -> list[Manual]:
        rel = self._releases.get(release_id)
        if rel is None:
            return []
        return sorted((d for d in rel.documents.values() if d.appliance_id == appliance_id), key=lambda d: d.version_id)

    # GraphInspector
    def integrity(self, release_id: str) -> GraphIntegrity:
        rel = self._releases.get(release_id, _Release())
        incomplete = sum(1 for u in rel.instructions.values() if not self._complete(rel, u))
        used = {r.type for r in RELATIONSHIPS} if rel.instructions else set()
        if rel.entities:
            used.add("NAMES")
        return GraphIntegrity(
            instructions=len(rel.instructions),
            incomplete_instructions=incomplete,
            entities=len(rel.entities),
            documents=len(rel.documents),
            relationship_types=tuple(sorted(used)),
        )

    def instructions(self, release_id: str) -> list[UseInstruction]:
        rel = self._releases.get(release_id)
        return sorted(rel.instructions.values(), key=_order) if rel else []

    @staticmethod
    def _complete(rel: _Release, u: UseInstruction) -> bool:
        return (
            u.appliance_id in rel.appliances
            and (EntityKind.FOOD, u.food_id) in rel.entities
            and (EntityKind.MODE, u.mode_id) in rel.entities
            and u.evidence.doc_version_id in rel.documents
        )


def _order(u: UseInstruction) -> tuple[str, str, int, int]:
    return (u.appliance_id, u.accessory.lower(), u.evidence.page, u.evidence.row or 0)
