"""The five resolution layers. Each does one thing and leaves the state for the next. A human decision always wins."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from kg_poc.docint.graph.model import Decision, Entity, Mention, ReviewPair, SameAs
from kg_poc.docint.graph.ports import PairJudge, ResolutionLayer
from kg_poc.docint.graph.resolution.names import clean_name, similarity, split_suffix
from kg_poc.docint.graph.resolution.state import Candidate, Node, ResolutionState, entity_id, pair_id

FUZZY_LABELS = ("Organization", "Person")


class ExactNameLayer:
    """Layer 1: the same name after cleaning is the same entity. Aliases are kept, nothing is lost."""

    name = "exact"

    def apply(self, state: ResolutionState) -> None:
        """Apply this resolution layer to the shared state."""
        for m in state.mentions:
            node = state.nodes.setdefault(entity_id(m.label, m.name), Node(entity_id(m.label, m.name), m.label))
            node.names[m.name] += 1
            node.mention_ids.append(m.id)
            node.chunk_ids.add(m.chunk_id)
            node.ids.update(m.ids)
            node.confidence = max(node.confidence, m.confidence)


class DecisionLayer:
    """People decide first: a 'same' answer merges, a 'different' answer blocks every later layer for that pair."""

    name = "decisions"

    def apply(self, state: ResolutionState) -> None:
        """Apply this resolution layer to the shared state."""
        for d in state.decisions:
            if d.verdict == "different":
                state.forbid(d.a_id, d.b_id)
        for d in state.decisions:
            if d.verdict == "same":
                state.merge(d.a_id, d.b_id, layer=0, method="human decision", confidence=1.0, decided_by="human")


class StrongIdLayer:
    """Layer 2: the same tax id, domain or contract number is the same thing."""

    name = "strong-id"

    def apply(self, state: ResolutionState) -> None:
        """Apply this resolution layer to the shared state."""
        by_id: dict[tuple[str, str, str], list[str]] = {}
        for node in state.nodes.values():
            for kind_value in sorted(node.ids):
                by_id.setdefault((node.label, *kind_value), []).append(node.id)
        for (_, kind, value), node_ids in sorted(by_id.items()):
            for other in node_ids[1:]:
                state.merge(
                    node_ids[0], other, layer=2, method=f"same {kind} {value}", confidence=0.99, decided_by="system"
                )


class CandidatePairLayer:
    """Layer 3: pairs worth a closer look. Cheap rules only; the decision is made by the judge."""

    name = "candidates"

    def __init__(self, labels: Sequence[str] = FUZZY_LABELS, min_score: float = 0.8) -> None:
        """Create the candidate pair layer."""
        self._labels = labels
        self._min = min_score

    def apply(self, state: ResolutionState) -> None:
        """Apply this resolution layer to the shared state."""
        nodes = [n for n in sorted(state.nodes.values(), key=lambda n: n.id) if n.label in self._labels]
        for i, a in enumerate(nodes):
            for b in nodes[i + 1 :]:
                if a.label != b.label or state.together(a.id, b.id):
                    continue
                found = self._compare(a, b, state)
                if found:
                    state.candidates.append(found)

    def _compare(self, a: Node, b: Node, state: ResolutionState) -> Candidate | None:
        """Compare two nodes and return a candidate pair, or None when they differ."""
        stem_a, fam_a = split_suffix(clean_name(a.display))
        stem_b, fam_b = split_suffix(clean_name(b.display))
        if fam_a and fam_b and fam_a != fam_b:
            return None
        score = similarity(stem_a, stem_b)
        ta, tb = set(stem_a.split()), set(stem_b.split())
        contained = bool(ta) and bool(tb) and (ta < tb or tb < ta)
        if score < self._min and not contained:
            return None
        shared = len(state.neighbors(a.id) & state.neighbors(b.id))
        reason = "one name contains the other" if contained and score < self._min else f"names are {score:.2f} alike"
        return Candidate(a.id, b.id, score, reason, shared)


@dataclass(frozen=True, slots=True)
class Judgement:
    """The verdict of a pair judge with its confidence and reason."""

    answer: str
    reason: str


class RuleJudge:
    """Layer 4 without a model.

    Layer 4 without a model: same stem and compatible suffix means same; a conflicting id means different; anything
    in between is unsure and goes to a person.
    """

    def judge(self, a: Entity, b: Entity, candidate: Candidate) -> Judgement:
        """Judge whether two candidate entities are the same."""
        ids_a, ids_b = dict(a.ids), dict(b.ids)
        for kind in ids_a.keys() & ids_b.keys():
            if ids_a[kind] != ids_b[kind]:
                return Judgement("different", f"different {kind}")
        if candidate.score >= 0.9:
            return Judgement("same", "same name apart from the legal suffix")
        if candidate.score >= 0.8:
            return Judgement("unsure", "names are close but not the same")
        return Judgement("unsure", candidate.reason)


class JudgeLayer:
    """Resolution layer that asks a judge about each candidate pair."""

    name = "judge"

    def __init__(self, judge: PairJudge) -> None:
        """Create the judge layer."""
        self._judge = judge

    def apply(self, state: ResolutionState) -> None:
        """Apply this resolution layer to the shared state."""
        for c in state.candidates:
            if not state.can_merge(c.a_id, c.b_id):
                continue
            verdict = self._judge.judge(state.entity(c.a_id), state.entity(c.b_id), c)
            if verdict.answer == "same":
                state.merge(
                    c.a_id,
                    c.b_id,
                    layer=4,
                    method=f"judge: {verdict.reason}",
                    confidence=max(c.score, 0.9),
                    decided_by="judge",
                )
            elif verdict.answer == "different":
                state.forbid(c.a_id, c.b_id)
            else:
                state.unsure.append((c, verdict.reason))


class ReviewLayer:
    """Layer 5: what the judge could not decide waits for a person. Nothing is merged on a guess."""

    name = "review"

    def apply(self, state: ResolutionState) -> None:
        """Apply this resolution layer to the shared state."""
        for c, reason in state.unsure:
            if state.can_merge(c.a_id, c.b_id):
                text = f"{reason} (shared neighbors: {c.shared_neighbors})"
                state.review.append(ReviewPair(pair_id(c.a_id, c.b_id), c.a_id, c.b_id, text, c.score))


class LayeredResolver:
    """Runs the layers in order over the mentions. The same mentions and decisions always give the same result."""

    def __init__(self, layers: Sequence[ResolutionLayer]) -> None:
        """Create the layered resolver."""
        self._layers = tuple(layers)

    def resolve(
        self, mentions: Sequence[Mention], decisions: Sequence[Decision]
    ) -> tuple[list[Entity], list[SameAs], list[ReviewPair]]:
        """Resolve mentions into entities, merge links and review items."""
        state = ResolutionState(mentions, decisions)
        for layer in self._layers:
            layer.apply(state)
        return state.entities(), state.same_as, state.review
