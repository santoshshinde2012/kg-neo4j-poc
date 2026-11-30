"""Entity resolution by governed vocabulary. Every candidate is returned so ambiguity stays visible."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable

from kg_poc.domain.model import Entity, EntityKind
from kg_poc.ingest.extract.text import normalize


class VocabularyResolver:
    """Resolver that matches mentions to the vocabulary of foods, modes and places."""

    def __init__(self, entities: Iterable[Entity]) -> None:
        """Create the vocabulary resolver."""
        self._index: dict[tuple[EntityKind, str], list[str]] = defaultdict(list)
        for entity in entities:
            for name in entity.all_names():
                key = (entity.kind, normalize(name))
                if entity.id not in self._index[key]:
                    self._index[key].append(entity.id)

    def candidates(self, kind: EntityKind, mention: str) -> tuple[str, ...]:
        """Return the ids this mention could refer to."""
        return tuple(sorted(self._index.get((kind, normalize(mention)), [])))
