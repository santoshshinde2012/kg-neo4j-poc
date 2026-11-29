"""Name resolution: a name in a question becomes one entity, or an answer that says why it did not."""

from __future__ import annotations

from kg_poc.domain.answers import Answer, AnswerStatus
from kg_poc.domain.model import Entity, EntityKind
from kg_poc.ports import EntityLookup


class NameResolver:
    def __init__(self, entities: EntityLookup) -> None:
        self._entities = entities

    def resolve(self, rid: str, kind: EntityKind, name: str) -> Entity | Answer:
        found = self._entities.find_entities(rid, kind, name)
        if len(found) == 1:
            return found[0]
        if not found:
            return Answer("", AnswerStatus.UNKNOWN_NAME, rid, notes=(f"'{name}' does not match any {kind.value}.",))
        return Answer(
            "",
            AnswerStatus.AMBIGUOUS_NAME,
            rid,
            candidates={name: tuple(f"{e.id} ({e.name})" for e in found)},
            notes=(f"'{name}' matches {len(found)} {kind.value} entities; choose one instead of letting us guess.",),
        )
