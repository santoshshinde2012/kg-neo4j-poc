"""Plain-text views of the entity graph."""

from __future__ import annotations

from collections.abc import Sequence

from kg_poc.docint.graph.communities.model import Community
from kg_poc.docint.graph.integrity import RULES
from kg_poc.docint.graph.model import Entity, Fact, GraphBuild


def _names(build: GraphBuild) -> dict[str, str]:
    """Map entity ids to display names."""
    return {e.id: e.name for e in build.entities}


def build_summary(build: GraphBuild, problems: Sequence[str]) -> str:
    """Format a one-screen summary of a graph build."""
    counts = build.counts()
    by_label: dict[str, int] = {}
    for e in build.entities:
        if not e.merged_into:
            by_label[e.label] = by_label.get(e.label, 0) + 1
    lines = [
        f"graph run {build.run_id} (extractor {build.extractor}, cache hits {build.cache_hits})",
        "entities: " + ", ".join(f"{label} {n}" for label, n in sorted(by_label.items())),
        f"mentions {counts['Mention']}, facts {counts['Fact']}, SAME_AS {counts['SAME_AS']}, "
        f"REFERS_TO {counts['REFERS_TO']}, waiting for review {counts['Review']}",
    ]
    names = _names(build)
    for s in build.same_as:
        if s.status == "active":
            lines.append(
                f"  same: {names.get(s.source_id, s.source_id)} = {names.get(s.target_id, s.target_id)} "
                f"(layer {s.layer}, {s.method}, {s.confidence:.2f}, by {s.decided_by})  [{s.id}]"
            )
    lines.extend(f"  review: {r.a_id} ~ {r.b_id}: {r.reason}" for r in build.review if r.status == "open")
    lines.append(f"left out by the checker: {len(build.dropped)}")
    lines.extend(f"  dropped: {d.what} ({d.reason})" for d in build.dropped[:10])
    lines.extend(f"  unresolved reference: {u}" for u in build.unresolved)
    lines.append(f"integrity: ok ({len(RULES)} rules)" if not problems else f"integrity: {len(problems)} problem(s)")
    lines.extend(f"  - {p}" for p in problems)
    return "\n".join(lines)


def entity_table(entities: Sequence[Entity]) -> str:
    """Format the entities as a table."""
    rows = [f"entities: {len(entities)}"]
    for e in entities:
        alias = f"  aliases: {', '.join(e.aliases)}" if e.aliases else ""
        merged = f"  (same as {e.merged_into})" if e.merged_into else ""
        flag = "  [low confidence]" if e.low_confidence else ""
        rows.append(
            f"  {e.id:<44} {e.label:<12} {e.mention_count:>2} mentions  {e.confidence:.2f}{alias}{merged}{flag}"
        )
    return "\n".join(rows)


def _fact_line(f: Fact, names: dict[str, str], outgoing: bool) -> str:
    """Format one fact as a line."""
    other = names.get(f.target_id if outgoing else f.source_id, "?")
    kind = f"{f.type}:{f.related_kind}" if f.related_kind else f.type
    arrow = f"-[{kind}]->" if outgoing else f"<-[{kind}]-"
    return f'  {arrow} {other}  ({f.confidence:.2f}, {f.chunk_id.split(":")[-1]} of {f.doc_id})  "{f.sentence[:80]}"'


def entity_detail(build: GraphBuild, entity: Entity) -> str:
    """Format everything known about one entity."""
    names = _names(build)
    group = {entity.id} | {e.id for e in build.entities if e.merged_into == entity.id}
    lines = [f"{entity.name}  [{entity.label}]  {entity.id}"]
    if entity.aliases:
        lines.append(f"  also written as: {', '.join(entity.aliases)}")
    if entity.ids:
        lines.append("  ids: " + ", ".join(f"{k} {v}" for k, v in entity.ids))
    lines.append(f"  {entity.mention_count} mentions, confidence {entity.confidence:.2f}")
    lines.extend(_fact_line(f, names, True) for f in build.facts if f.source_id in group)
    lines.extend(_fact_line(f, names, False) for f in build.facts if f.target_id in group)
    return "\n".join(lines)


def _record(build: GraphBuild, entity_id: str) -> str:
    """Format the stored record of one entity."""
    e = next((x for x in build.entities if x.id == entity_id), None)
    if e is None:
        return entity_id
    docs = sorted({m.doc_id for m in build.mentions if m.entity_id == e.id})
    ids = ", ".join(f"{k} {v}" for k, v in e.ids) or "no ids"
    return f"{e.name} [{e.label}]  {e.mention_count} mentions in {', '.join(docs)}  ({ids})"


def review_table(build: GraphBuild) -> str:
    """Format the review queue as a table."""
    queue = [r for r in build.review if r.status == "open"]
    lines = [f"waiting for review: {len(queue)}"]
    for r in queue:
        lines.append(f"  A: {_record(build, r.a_id)}")
        lines.append(f"  B: {_record(build, r.b_id)}")
        lines.append(f"     why: {r.reason}")
        lines.append(f"     decide with: ./run.sh docs graph decide {r.id} same|different")
    lines.extend(f"  closed: {r.id}" for r in build.review if r.status == "closed")
    return "\n".join(lines)


def communities_line(found: Sequence[Community]) -> str:
    """Format a one-line count of communities."""
    return f"communities: {len(found)} built, {sum(c.size for c in found)} entities grouped"


def communities_table(found: Sequence[Community], *, full: bool = False) -> str:
    """Format the communities as a table."""
    if not found:
        return "no communities yet (run ./run.sh docs graph communities --refresh)"
    lines = [communities_line(found)]
    for c in found:
        shown = ", ".join(c.doc_ids[:3]) + (" ..." if len(c.doc_ids) > 3 else "")
        lines.append(f"  {c.id}  {c.size:>3} entities  {c.title}  [{shown}]")
        if full:
            lines += [f"       {c.summary}", ""]
    return "\n".join(lines)
