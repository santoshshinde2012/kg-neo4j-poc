"""The answer ladder.

The decision is made here, from checks outside the model: how well the evidence covers the question, whether claims
were supported, how old and how clean the sources are, and whether documents disagree.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import replace

from kg_poc.docint.qa.model import Cause, Claim, Conflict, DocAnswer, EvidenceItem, Review, Rung
from kg_poc.docint.qa.terms import support, terms

MAX_SHOWN = 3
STRONG = 0.6
THIN = 0.34
RELATED = 0.15
LOW_QUALITY = 0.8
EXACT_KINDS = frozenset({"table", "count", "community", "count_row"})
GENERAL_LABEL = "General knowledge, not from your documents"


class LadderPolicy:
    """Decides the answer-ladder rung from the reviewed claims and evidence."""

    def decide(self, review: Review) -> DocAnswer:
        """Decide the answer-ladder rung for the reviewed evidence."""
        base = DocAnswer(
            unsupported=len(review.removed),
            question=review.question,
            rung=Rung.DECLINE,
            text="",
            route=review.route,
            searched=review.evidence.searched,
            notes=review.evidence.notes,
        )
        if review.choices and review.evidence:
            return self._ask_back(base, review)
        wanted = terms(review.question)
        by_id = {i.id: i for i in review.evidence.items}
        scored = [
            (self._claim_fit(wanted, c, by_id, review.evidence.weights), c) for c in review.claims if c.evidence_ids
        ]
        scored.sort(key=lambda t: -t[0])
        usable = [c for fit, c in scored if fit >= THIN][:MAX_SHOWN]
        if not usable:
            return self._decline(base, review)
        best = scored[0][0]
        review = replace(review, conflicts=tuple(c for c in review.conflicts if _involves(c, usable)))
        cited = self._cited(review, usable)
        missing = self._missing_parts(review.question, cited, review.evidence.weights)
        warnings = self._warnings(review, cited, best)
        rung = Rung.ANSWER
        if warnings:
            rung = Rung.WARNING
        if missing or review.removed:
            rung = Rung.PARTIAL
            if missing:
                warnings.append("no evidence was found for: " + "; ".join(missing))
            if review.removed:
                warnings.append(
                    f"{len(review.removed)} statement(s) were removed because the sources do not support them"
                )
        text = self._text(usable, review.conflicts)
        return replace(
            base,
            rung=rung,
            text=text,
            claims=tuple(usable),
            evidence=tuple(cited),
            warnings=tuple(warnings),
            cause=Cause.DOCUMENTS_DISAGREE if review.conflicts else None,
        )

    def _claim_fit(
        self, wanted: set[str], claim: Claim, by_id: dict[str, EvidenceItem], weights: Mapping[str, float]
    ) -> float:
        """Score how well a claim fits what the question wants."""
        return max((self._fit(wanted, by_id[i], weights) for i in claim.evidence_ids if i in by_id), default=0.0)

    @staticmethod
    def _cited(review: Review, claims: list[Claim]) -> list[EvidenceItem]:
        """Return the evidence items the claims cite."""
        ids = {i for c in claims for i in c.evidence_ids}
        return [i for i in review.evidence.items if i.id in ids]

    @staticmethod
    def _fit(wanted: set[str], item: EvidenceItem, weights: Mapping[str, float]) -> float:
        """Score how well an item fits what the question wants."""
        if item.kind in EXACT_KINDS:
            return 1.0
        # words that only name the document are not evidence that this passage answers the question
        content = wanted - terms(item.doc_title) or wanted
        body = f"{item.text} {item.section}"
        fit = support(content, body, weights)
        rarest = max(content, key=lambda w: (weights.get(w, 1.0), w))
        if rarest not in terms(body):  # the word that tells documents apart most is missing
            return min(fit, THIN - 0.01)
        return fit

    @staticmethod
    def _warnings(review: Review, cited: list[EvidenceItem], best: float) -> list[str]:
        """Build the warnings for an answer."""
        out: list[str] = []
        if best < STRONG:
            out.append("the evidence is thin: only part of the question's words appear in it")
        for item in cited:
            if item.quality is not None and item.quality < LOW_QUALITY:
                out.append(f"{item.doc_title} page {item.page} was read from a picture; check the page image")
            if item.low_confidence:
                out.append(f"a link used here has low confidence ({item.doc_title}, page {item.page})")
            if not review.ctx.as_of and item.valid_to and item.kind == "chunk":
                out.append(f"{item.doc_title} {item.version} was replaced on {item.valid_to}")
        for c in review.conflicts:
            out.append(_conflict_line(c))
        return list(dict.fromkeys(out))

    @staticmethod
    def _missing_parts(question: str, cited: list[EvidenceItem], weights: Mapping[str, float]) -> list[str]:
        """Return the parts of the question the evidence does not cover."""
        parts = [p.strip() for p in re.split(r"\band\b|;|,|\?\s*(?=\w)", question.rstrip("?")) if len(terms(p)) >= 1]
        if len(parts) < 2:
            return []
        pooled = " ".join(f"{i.text} {i.doc_title} {i.section}" for i in cited)
        return [p for p in parts if support(terms(p), pooled, weights) < 0.5]

    @staticmethod
    def _text(claims: list[Claim], conflicts: tuple[Conflict, ...]) -> str:
        """Write the answer text from the claims and conflicts."""
        shown = {i.id for c in conflicts for i in (c.newest, *c.older)}
        plain = [c for c in claims if not set(c.evidence_ids) <= shown]
        lines = [" ".join(f"{c.text} [{', '.join(c.evidence_ids)}]" for c in plain)] if plain else []
        for c in conflicts:
            lines.append(f"Newest ({_span(c.newest)}): {c.newest.text} [{c.newest.id}]")
            lines += [f"Older ({_span(o)}): {o.text} [{o.id}]" for o in c.older]
        return "\n".join(lines)

    def _decline(self, base: DocAnswer, review: Review) -> DocAnswer:
        """Build the COULD NOT ANSWER result."""
        if review.general:
            return replace(
                base,
                rung=Rung.WARNING,
                text=f"{GENERAL_LABEL}: {review.general}",
                general_knowledge=True,
                warnings=(GENERAL_LABEL,),
                cause=Cause.NOT_IN_DOCUMENTS,
            )
        wanted = terms(review.question)
        related = tuple(i for i in review.evidence.items if self._fit(wanted, i, review.evidence.weights) >= RELATED)[
            :3
        ]
        cause = Cause.SEARCH_MISSED if review.retried and not review.evidence else Cause.NOT_IN_DOCUMENTS
        searched = ", ".join(review.evidence.searched) or "the documents"
        return replace(
            base,
            text=f"I could not find this. I looked in {searched}.",
            cause=cause,
            related=related,
            next_step="Ask with other words, name the document, or send the file that holds the answer.",
        )

    @staticmethod
    def _ask_back(base: DocAnswer, review: Review) -> DocAnswer:
        """Build the result that asks for the missing detail."""
        return replace(
            base,
            text="Which one do you mean?",
            cause=Cause.UNCLEAR,
            choices=review.choices,
        )


def _span(item: EvidenceItem) -> str:
    """Format where in a document the item came from."""
    end = f" to {item.valid_to}" if item.valid_to else " onward"
    return f"{item.doc_title} {item.version}, valid from {item.valid_from or '?'}{end}"


def _conflict_line(conflict: Conflict) -> str:
    """Format one conflict as a line."""
    return f"{conflict.newest.doc_title} has versions that differ; the newest is {conflict.newest.version}"


def _involves(conflict: Conflict, claims: list[Claim]) -> bool:
    """Return whether the conflict involves any of the claims."""
    ids = {i for c in claims for i in c.evidence_ids}
    return bool(ids & {i.id for i in (conflict.newest, *conflict.older)})
