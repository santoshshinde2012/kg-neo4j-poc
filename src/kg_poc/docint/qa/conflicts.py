"""Finds versions of one document that say different things about the question."""

from __future__ import annotations

from collections import defaultdict

from kg_poc.docint.qa.model import Conflict, Evidence, EvidenceItem
from kg_poc.docint.qa.terms import terms


class VersionConflicts:
    """Finds evidence from two versions of a document that disagree."""

    def find(self, evidence: Evidence) -> list[Conflict]:
        """Find conflicts in the evidence."""
        by_key: dict[str, list[EvidenceItem]] = defaultdict(list)
        for item in evidence.items:
            if item.doc_key and item.kind in {"chunk", "table"}:
                by_key[item.doc_key].append(item)
        out = []
        for key, items in sorted(by_key.items()):
            versions: dict[str, EvidenceItem] = {}
            for item in items:  # best-ranked item of each version
                versions.setdefault(item.doc_id, item)
            if len(versions) < 2:
                continue
            ordered = sorted(versions.values(), key=lambda i: (i.valid_from or "", i.version), reverse=True)
            newest = ordered[0]
            older = tuple(o for o in ordered[1:] if terms(o.text) != terms(newest.text))
            if older:
                out.append(Conflict(key, newest, older))
        return out
