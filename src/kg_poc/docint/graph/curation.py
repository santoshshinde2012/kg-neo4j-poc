"""A person's decisions about merges: answer a review question, or take a merge back. Neither deletes an entity."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace

from kg_poc.docint.graph.model import Decision, GraphBuild, ReviewPair, SameAs
from kg_poc.docint.graph.ports import EntityResolver, GraphReader, GraphWriter
from kg_poc.docint.graph.resolution.state import pair_id


def closed_pairs(
    open_pairs: Sequence[ReviewPair], decisions: Sequence[Decision], earlier: Sequence[ReviewPair]
) -> list[ReviewPair]:
    """Pairs a person answered stay in the queue as closed, so the history shows who decided what."""
    answered = {pair_id(d.a_id, d.b_id) for d in decisions}
    keep = [r for r in open_pairs if r.id not in answered]
    keep += [replace(r, status="closed") for r in earlier if r.id in answered]
    return keep


class MergeCuration:
    """Applies a person's merge or undo decision and resolves the entities again."""

    def __init__(self, reader: GraphReader, writer: GraphWriter, resolver: EntityResolver) -> None:
        """Create the merge curation."""
        self._reader = reader
        self._writer = writer
        self._resolver = resolver

    def decide(self, a_id: str, b_id: str, verdict: str) -> GraphBuild:
        """A person's answer about a pair. It is stored and wins over every later automatic decision."""
        if verdict not in ("same", "different"):
            raise ValueError("the answer must be 'same' or 'different'")
        current = self._reader.load()
        known = {e.id for e in current.entities}
        for side in (a_id, b_id):
            if side not in known:
                raise ValueError(f"no entity '{side}' (see ./run.sh docs graph review)")
        if a_id == b_id:
            raise ValueError("a pair needs two different entities")
        first, second = sorted((a_id, b_id))
        decisions = [d for d in current.decisions if (d.a_id, d.b_id) != (first, second)]
        decisions.append(Decision(first, second, verdict))
        return self._reresolve(current, decisions)

    def undo(self, same_as_id: str) -> GraphBuild:
        """Take back a merge. Both entities were never deleted, so only the link changes."""
        current = self._reader.load()
        link = next((s for s in current.same_as if s.id == same_as_id and s.status == "active"), None)
        if link is None:
            raise ValueError(f"no active SAME_AS link '{same_as_id}' (see ./run.sh docs graph show)")
        first, second = sorted((link.source_id, link.target_id))
        decisions = [d for d in current.decisions if (d.a_id, d.b_id) != (first, second)]
        decisions.append(Decision(first, second, "different"))
        return self._reresolve(current, decisions, undone=replace(link, status="undone"))

    def _reresolve(self, current: GraphBuild, decisions: list[Decision], undone: SameAs | None = None) -> GraphBuild:
        """Resolve entities again after a merge or an undo."""
        entities, same_as, review = self._resolver.resolve(current.mentions, decisions)
        old_undone = tuple(s for s in current.same_as if s.status == "undone" and (undone is None or s.id != undone.id))
        extra = (undone,) if undone is not None else ()
        build = replace(
            current,
            entities=tuple(entities),
            same_as=tuple(same_as) + old_undone + tuple(extra),
            review=tuple(closed_pairs(review, decisions, current.review)),
            decisions=tuple(decisions),
        )
        self._writer.write(build)
        return build
