"""A short walk over the entity graph.

Every step has a limit, so one very connected node (a super node such as the buyer that is party to every contract)
cannot flood the evidence.
"""

from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass

from kg_poc.docint.graph.model import Entity, Fact, GraphBuild
from kg_poc.docint.graph.resolution.names import clean_name

MAX_DEPTH = 2
FANOUT = 25  # most links followed out of one node


@dataclass(frozen=True, slots=True)
class WalkResult:
    """The entities and facts reached by a walk of the graph."""

    facts: tuple[Fact, ...]
    truncated: tuple[str, ...]  # names of nodes whose links were cut at the limit


def entities_in(text: str, build: GraphBuild) -> list[Entity]:
    """Canonical entities whose name or alias appears in the text (longer names first)."""
    cleaned = f" {clean_name(text)} "
    found: dict[str, Entity] = {}
    for e in build.entities:
        if e.merged_into:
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
    depth: int = MAX_DEPTH,
    fanout: int = FANOUT,
) -> WalkResult:
    """Walk the graph from a starting entity within a depth and fan-out."""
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
            touching = sorted(
                (
                    f
                    for f in build.facts
                    if (f.source_id in members or f.target_id in members)
                    and (valid_docs is None or f.doc_id in valid_docs)
                ),
                key=lambda f: (-f.confidence, f.id),
            )
            if len(touching) > fanout:
                truncated.append(names.get(node, node))
                touching = touching[:fanout]
            for f in touching:
                facts.setdefault(f.id, f)
                nxt.update({canon.get(f.source_id, f.source_id), canon.get(f.target_id, f.target_id)})
        frontier = nxt - seen_nodes
    return WalkResult(tuple(sorted(facts.values(), key=lambda f: (-f.confidence, f.id))), tuple(truncated))
