"""A short walk over the entity graph.

Every step has a limit, so one very connected node (a super node such as the buyer that is party to every contract)
cannot flood the evidence.
"""

from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass

from kg_poc.docint.access import Scope
from kg_poc.docint.graph.model import Entity, Fact, GraphBuild
from kg_poc.docint.graph.resolution.names import clean_name

MAX_DEPTH = 2
FANOUT = 25  # most links followed out of one node


@dataclass(frozen=True, slots=True)
class WalkResult:
    """The entities and facts reached by a walk of the graph."""

    facts: tuple[Fact, ...]
    truncated: tuple[str, ...]  # names of nodes whose links were cut at the limit


def visible_entities(build: GraphBuild, scope: Scope) -> frozenset[str]:
    """Ids of the entities the scope may see: mentioned in a document it may read, with their canonical entity."""
    canon = {e.id: (e.merged_into or e.id) for e in build.entities}
    seen: set[str] = set()
    for m in build.mentions:
        if scope.permits(m.doc_id) and m.entity_id:
            seen |= {m.entity_id, canon.get(m.entity_id, m.entity_id)}
    return frozenset(seen)


def entities_in(text: str, build: GraphBuild, visible: Collection[str] | None = None) -> list[Entity]:
    """Canonical entities whose name or alias appears in the text (longer names first), limited to the visible ones."""
    cleaned = f" {clean_name(text)} "
    found: dict[str, Entity] = {}
    for e in build.entities:
        if e.merged_into or (visible is not None and e.id not in visible):
            continue
        names = (e.name, *e.aliases)
        if any(f" {clean_name(n)} " in cleaned for n in names if len(clean_name(n)) > 2):
            found[e.id] = e
    return sorted(found.values(), key=lambda e: (-len(e.name), e.id))


def group_ids(build: GraphBuild, entity_id: str) -> set[str]:
    """An entity and every alias entity merged into it."""
    return {entity_id} | {e.id for e in build.entities if e.merged_into == entity_id}


def walk(
    build: GraphBuild,
    start: Collection[str],
    *,
    valid_docs: Collection[str] | None = None,
    scope: Scope | None = None,
    depth: int = MAX_DEPTH,
    fanout: int = FANOUT,
) -> WalkResult:
    """Walk the graph from a starting entity within a depth and fan-out.

    With a scope, access is checked on every hop: a link whose evidence sits in a document the scope may not read is
    never followed, so the walk cannot reach the node behind it. Withheld links are reported by id.
    """
    denied: set[str] = set()
    names = {e.id: e.name for e in build.entities}
    canon = {e.id: (e.merged_into or e.id) for e in build.entities}
    seen_nodes: set[str] = set()
    frontier = {canon.get(s, s) for s in start}
    facts: dict[str, Fact] = {}
    truncated: list[str] = []
    for _ in range(depth):
        nxt: set[str] = set()
        for node in sorted(frontier):
            if node in seen_nodes:
                continue
            seen_nodes.add(node)
            members = group_ids(build, node)
            around = [f for f in build.facts if f.source_id in members or f.target_id in members]
            if scope is not None:
                denied.update(f.id for f in around if not scope.permits(f.doc_id))
                around = [f for f in around if scope.permits(f.doc_id)]
            touching = sorted(
                (f for f in around if valid_docs is None or f.doc_id in valid_docs),
                key=lambda f: (-f.confidence, f.id),
            )
            if len(touching) > fanout:
                truncated.append(names.get(node, node))
                touching = touching[:fanout]
            for f in touching:
                facts.setdefault(f.id, f)
                nxt.update({canon.get(f.source_id, f.source_id), canon.get(f.target_id, f.target_id)})
        frontier = nxt - seen_nodes
    if scope is not None:
        scope.deny("fact", denied)
    return WalkResult(tuple(sorted(facts.values(), key=lambda f: (-f.confidence, f.id))), tuple(truncated))
