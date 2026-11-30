"""Community reports written from what the graph holds.

A community report written from what the graph holds: the main entities, how they are linked, the documents they
come from and one sentence of evidence per link type. No model, so it cannot add anything the sources do not say.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence

from kg_poc.docint.graph.model import GraphBuild

TOP_ENTITIES = 5
SENTENCES = 2


class RuleSummarizer:
    """Writes a community report from the graph without a model."""

    def summarize(self, members: Sequence[str], build: GraphBuild, doc_titles: Mapping[str, str]) -> tuple[str, str]:
        """(title, report) for one group of entity ids."""
        inside = set(members)
        entities = {e.id: e for e in build.entities}
        facts = [f for f in build.facts if f.source_id in inside and f.target_id in inside]
        degree = Counter(f.source_id for f in facts) + Counter(f.target_id for f in facts)
        ranked = sorted(inside, key=lambda i: (-degree[i], -entities[i].mention_count, entities[i].name))
        business = [i for i in ranked if entities[i].label != "Clause"] or ranked
        title = " / ".join(entities[i].name for i in business[:3])
        docs = sorted({m.doc_id for m in build.mentions if m.entity_id in inside})
        titles = ", ".join(doc_titles.get(d, d) for d in docs[:4]) + (
            f" and {len(docs) - 4} more" if len(docs) > 4 else ""
        )
        kinds = ", ".join(f"{n} {t}" for t, n in Counter(f.type for f in facts).most_common()) or "no links"
        main = ", ".join(f"{entities[i].name} ({entities[i].label})" for i in business[:TOP_ENTITIES])
        examples = []
        for f in sorted(facts, key=lambda f: (-f.confidence, f.id)):
            if f.sentence and f.sentence not in examples:
                examples.append(f.sentence)
            if len(examples) == SENTENCES:
                break
        parts = [
            f"{len(inside)} linked entities across {len(docs)} document(s) ({titles}).",
            f"Main entities: {main}.",
            f"Links: {kinds}.",
            *(f"Evidence: {s}" for s in examples),
        ]
        return title, " ".join(p if p.endswith((".", "!", "?")) else p + "." for p in parts)
