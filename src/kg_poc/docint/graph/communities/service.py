"""Builds communities from the entity graph, writes a report for each, and keeps them current."""

from __future__ import annotations

from collections import defaultdict

from kg_poc.docint.access import Scope
from kg_poc.docint.graph.communities.model import Community
from kg_poc.docint.graph.communities.ports import CommunityDetector, CommunityStore, CommunitySummarizer
from kg_poc.docint.graph.ports import GraphReader
from kg_poc.docint.ports import DocReader
from kg_poc.docint.qa.terms import terms
from kg_poc.ports import Clock

# a clause hangs off its contract; the links between businesses and products are what group the graph
_WEIGHT = {"HAS_CLAUSE": 0.25, "HAS_OBLIGATION": 0.25}
MIN_MEMBERS = 3  # a pair of entities is a fact, not a community
ID_WIDTH = 3


class CommunityService:
    """Detect, report and store the communities of the current entity graph. Safe to run again on a schedule."""

    def __init__(
        self,
        reader: GraphReader,
        docs: DocReader,
        detector: CommunityDetector,
        summarizer: CommunitySummarizer,
        *,
        store: CommunityStore,
        clock: Clock,
    ) -> None:
        """Create the community service."""
        self._reader = reader
        self._docs = docs
        self._detector = detector
        self._summarizer = summarizer
        self._store = store
        self._clock = clock

    def refresh(self) -> list[Community]:
        """Detect communities again and store them."""
        self._store.ensure_schema()
        build = self._reader.load()
        canonical = {e.id for e in build.entities if not e.merged_into}
        merged = {e.id: e.merged_into for e in build.entities if e.merged_into}

        def root(entity_id: str) -> str:
            seen = set()
            while entity_id in merged and entity_id not in seen:
                seen.add(entity_id)
                entity_id = merged[entity_id]
            return entity_id

        edges: dict[tuple[str, str], float] = defaultdict(float)
        for f in build.facts:
            a, b = sorted((root(f.source_id), root(f.target_id)))
            if a != b and a in canonical and b in canonical:
                edges[(a, b)] += _WEIGHT.get(f.type, 1.0)
        groups = [g for g in self._detector.detect(edges) if len(g) >= MIN_MEMBERS]
        titles = {d.id: d.title for d in self._docs.documents()}
        now = self._clock.now_iso()
        found: list[Community] = []
        for group in sorted(groups, key=lambda g: (-len(g), sorted(g))):
            members = tuple(sorted(group))
            title, report = self._summarizer.summarize(members, build, titles)
            docs = tuple(sorted({m.doc_id for m in build.mentions if root(m.entity_id) in group}))
            found.append(Community(f"C{len(found) + 1:0{ID_WIDTH}d}", title, report, members, docs, now))
        self._store.replace(found)
        return found

    def communities(self) -> list[Community]:
        """Return the stored communities."""
        return self._store.load()


class StoredCommunities:
    """Answer whole-collection questions from the stored reports.

    Answers whole-collection questions from the stored reports: the ones that share words with the question, or the
    largest ones when the question is about everything.
    """

    def __init__(self, store: CommunityStore) -> None:
        """Create the stored communities."""
        self._store = store

    def summaries(self, question: str, limit: int, scope: Scope) -> list[tuple[str, str]]:
        """(community title, summary) pairs that best match the question, for what the scope may read.

        A report mixes what its documents say, so a community is shown only when every document it draws on is
        readable. One that is not is left out whole and reported by id.
        """
        stored = self._store.load()
        found = [c for c in stored if c.doc_ids and all(scope.permits(d) for d in c.doc_ids)]
        scope.deny("community", (c.id for c in stored if c not in found))
        wanted = terms(question)
        scored = [(len(wanted & terms(f"{c.title} {c.summary}")), c) for c in found]
        matching = sorted((s for s in scored if s[0] > 0), key=lambda s: (-s[0], -s[1].size, s[1].id))
        ranked = matching or sorted(scored, key=lambda s: (-s[1].size, s[1].id))
        return [(c.title, c.summary) for _, c in ranked[:limit]]
