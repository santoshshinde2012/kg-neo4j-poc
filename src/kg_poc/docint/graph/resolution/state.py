"""The working state shared by the resolution layers: nodes, groups, forbidden pairs and what was decided."""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field

from kg_poc.docint.graph.model import Decision, Entity, IdPair, Mention, ReviewPair, SameAs
from kg_poc.docint.graph.resolution.names import clean_name

LOW_CONFIDENCE = 0.7


def entity_id(label: str, name: str) -> str:
    """Build the stable id of an entity from its label and name."""
    return f"{label.lower()}:{clean_name(name).replace(' ', '-')}"


def pair_id(a: str, b: str) -> str:
    """Build the stable id of a pair, whatever the order."""
    first, second = sorted((a, b))
    return f"{first}~{second}"


@dataclass(slots=True)
class Node:
    """One mention group during resolution."""

    id: str
    label: str
    names: Counter[str] = field(default_factory=Counter)
    mention_ids: list[str] = field(default_factory=list)
    chunk_ids: set[str] = field(default_factory=set)
    ids: set[IdPair] = field(default_factory=set)
    confidence: float = 0.0

    @property
    def mentions(self) -> int:
        """Return how many mentions the node has."""
        return len(self.mention_ids)

    @property
    def display(self) -> str:
        """Return the name to show for the node."""
        return sorted(self.names.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]


@dataclass(frozen=True, slots=True)
class Candidate:
    """A pair of nodes that might be the same entity."""

    a_id: str
    b_id: str
    score: float
    reason: str
    shared_neighbors: int = 0


@dataclass(slots=True)
class ResolutionState:
    """The groups, bans and decisions shared by the resolution layers."""

    mentions: Sequence[Mention]
    decisions: Sequence[Decision]
    nodes: dict[str, Node] = field(default_factory=dict)
    same_as: list[SameAs] = field(default_factory=list)
    candidates: list[Candidate] = field(default_factory=list)
    unsure: list[tuple[Candidate, str]] = field(default_factory=list)
    review: list[ReviewPair] = field(default_factory=list)
    _parent: dict[str, str] = field(default_factory=dict)
    _forbidden: set[frozenset[str]] = field(default_factory=set)

    def root(self, node_id: str) -> str:
        """Return the group a node belongs to."""
        while self._parent.get(node_id, node_id) != node_id:
            node_id = self._parent[node_id]
        return node_id

    def together(self, a: str, b: str) -> bool:
        """Return whether two nodes are already in one group."""
        return self.root(a) == self.root(b)

    def members(self, root: str) -> list[str]:
        """Return the node ids in a group."""
        return [n for n in self.nodes if self.root(n) == root]

    def forbid(self, a: str, b: str) -> None:
        """Record that two nodes must never be merged."""
        self._forbidden.add(frozenset((a, b)))

    def decided_different(self, a: str, b: str) -> bool:
        """Return whether a person decided the two nodes differ."""
        ga, gb = self.members(self.root(a)), self.members(self.root(b))
        return any(frozenset((x, y)) in self._forbidden for x in ga for y in gb)

    def can_merge(self, a: str, b: str) -> bool:
        """Return whether merging the two nodes is allowed."""
        return a in self.nodes and b in self.nodes and not self.together(a, b) and not self.decided_different(a, b)

    def merge(self, a: str, b: str, *, layer: int, method: str, confidence: float, decided_by: str) -> bool:
        """Merge two groups and record why, returning whether anything changed."""
        if not self.can_merge(a, b):
            return False
        big, small = sorted((a, b), key=self._rank)
        self._parent[self.root(small)] = self.root(big)
        self.same_as.append(
            SameAs(f"sameas:{small}>{big}", small, big, layer, method, round(confidence, 3), decided_by)
        )
        return True

    def neighbors(self, node_id: str) -> set[str]:
        """Other nodes that were seen in the same chunks."""
        chunks = self.nodes[node_id].chunk_ids
        return {n for n, node in self.nodes.items() if n != node_id and node.chunk_ids & chunks}

    def _rank(self, node_id: str) -> tuple[int, int, int, str]:
        """The more mentioned, better identified and fuller name ranks first; the id breaks the last tie."""
        node = self.nodes[node_id]
        return (-node.mentions, -len(node.ids), -len(node.display), node_id)

    def canonical(self, root: str) -> str:
        """Return the id of the entity that represents a group."""
        return min(self.members(root), key=self._rank)

    def entity(self, node_id: str) -> Entity:
        """Build the entity for a node."""
        node = self.nodes[node_id]
        canon = self.canonical(self.root(node_id))
        group = self.members(self.root(node_id)) if canon == node_id else [node_id]
        names: Counter[str] = Counter()
        for g in group:
            names.update(self.nodes[g].names)
        aliases = tuple(sorted(n for n in names if n != node.display)) if canon == node_id else ()
        ids = sorted({i for g in group for i in self.nodes[g].ids})
        confidence = max(self.nodes[g].confidence for g in group)
        return Entity(
            id=node_id,
            name=node.display,
            label=node.label,
            aliases=aliases,
            confidence=round(confidence, 3),
            mention_count=sum(self.nodes[g].mentions for g in group),
            low_confidence=confidence < LOW_CONFIDENCE,
            ids=tuple(ids),
            merged_into="" if canon == node_id else canon,
        )

    def entities(self) -> list[Entity]:
        """Build the final entities, one per group."""
        return [self.entity(n) for n in sorted(self.nodes)]
