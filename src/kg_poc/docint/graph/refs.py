"""References between parts of the documents: "as per Policy 4.2", "see Annex B", "Clause 3".

Each becomes a REFERS_TO link from the chunk to the section it points at. When a policy has several versions the one
valid on the date of the referencing document wins. A reference that points at nothing is reported, never guessed.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass

from kg_poc.docint.graph.model import RefLink
from kg_poc.docint.model import Chunk, DocumentRecord, Section

_POLICY = re.compile(r"\bPolicy (\d+(?:\.\d+)*)\b")
_ANNEX = re.compile(r"\bAnnex ([A-Z])\b")
_CLAUSE = re.compile(r"\b(?:Section|Clause) (\d+(?:\.\d+)*)\b")


@dataclass(frozen=True, slots=True)
class _Ref:
    """A cross-reference found in text."""

    text: str
    kind: str  # policy, annex or clause
    key: str


def _references(text: str) -> list[_Ref]:
    """Find the cross-references, such as 'see section 2', in the text."""
    found = [_Ref(m.group(0), "policy", m.group(1)) for m in _POLICY.finditer(text)]
    found += [_Ref(m.group(0), "annex", m.group(1)) for m in _ANNEX.finditer(text)]
    found += [_Ref(m.group(0), "clause", m.group(1)) for m in _CLAUSE.finditer(text)]
    return found


def _matches(section: Section, ref: _Ref) -> bool:
    """Return whether the reference points at the section."""
    title = section.title.strip()
    if ref.kind == "annex":
        return re.match(rf"Annex {ref.key}\b", title) is not None
    return re.match(rf"{re.escape(ref.key)}(?![\d.]*\d)\b", title) is not None


class RegexReferenceLinker:
    """Links a chunk to the section it names, such as "see section 2"."""

    def link(
        self, chunks: Sequence[Chunk], sections: Sequence[Section], documents: Sequence[DocumentRecord]
    ) -> tuple[list[RefLink], list[str]]:
        """Links found, and a note for every reference that points at nothing."""
        docs = {d.id: d for d in documents}
        links: list[RefLink] = []
        unresolved: list[str] = []
        seen: set[tuple[str, str, str]] = set()
        for chunk in sorted(chunks, key=lambda c: c.id):
            if chunk.hidden:
                continue
            for ref in _references(chunk.text):
                target = self._target(ref, chunk, sections, docs)
                if target is None:
                    note = f"{docs[chunk.doc_id].id}: '{ref.text}' points at nothing in the corpus"
                    if note not in unresolved:
                        unresolved.append(note)
                elif target.id != chunk.section_id and (chunk.id, target.id, ref.text) not in seen:
                    seen.add((chunk.id, target.id, ref.text))
                    links.append(RefLink(chunk.id, target.id, ref.text))
        return links, unresolved

    def _target(
        self, ref: _Ref, chunk: Chunk, sections: Sequence[Section], docs: dict[str, DocumentRecord]
    ) -> Section | None:
        """Find the section a reference points at."""
        source = docs[chunk.doc_id]
        pool = [s for s in sections if _matches(s, ref)]
        if ref.kind == "clause":
            pool = [s for s in pool if s.doc_id == chunk.doc_id]
        else:  # a policy or an annex: the same document first, then any other
            if ref.kind == "policy":
                pool = [s for s in pool if "policy" in docs[s.doc_id].title.lower()]
            same = [s for s in pool if s.doc_id == chunk.doc_id]
            pool = same or [s for s in pool if s.doc_id != chunk.doc_id]
        return self._by_date(pool, docs, source.valid_from)

    @staticmethod
    def _by_date(pool: list[Section], docs: dict[str, DocumentRecord], day: str | None) -> Section | None:
        """Among versions of the same text, the one that was valid when the referencing document started."""
        if not pool:
            return None
        if day:
            valid = [s for s in pool if docs[s.doc_id].is_valid_on(day)]
            if valid:
                pool = valid
        return sorted(pool, key=lambda s: (docs[s.doc_id].valid_from or "", s.id))[-1]
