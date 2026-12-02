"""OCR quality by page: how sure the OCR engine was about the text it read from pictures and scans.

Every chunk read from a picture keeps the mean OCR confidence of its lines (``Chunk.quality``, 0 to 1). This report
works from the stored chunks, so it can be run at any time after ingest: per page, the confidence weighted by the
words each chunk holds, and the pages below a floor, which should be checked against the page image. Ingest already
warns about a weak scan once; this keeps the score visible afterwards and lets a run fail on it (``--strict``).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from kg_poc.docint.pictures import WEAK_SCAN
from kg_poc.docint.ports import DocReader

DEFAULT_FLOOR = WEAK_SCAN  # the same floor ingest uses to warn about a weak scan


@dataclass(frozen=True, slots=True)
class PageQuality:
    """The OCR confidence of one page, weighted by words, and how much text it covers."""

    doc_id: str
    page: int
    score: float
    words: int
    chunks: int


def measure(docs: DocReader) -> list[PageQuality]:
    """Score every page that has text read by OCR, in document and page order."""
    pages: dict[tuple[str, int], list[tuple[float, int]]] = {}
    for record in docs.documents():
        for chunk in docs.chunks(record.id):
            if chunk.quality is not None:
                pages.setdefault((chunk.doc_id, chunk.page), []).append(
                    (chunk.quality, max(len(chunk.text.split()), 1))
                )
    out = []
    for (doc_id, page), parts in sorted(pages.items()):
        words = sum(w for _, w in parts)
        out.append(PageQuality(doc_id, page, round(sum(q * w for q, w in parts) / words, 3), words, len(parts)))
    return out


def below(pages: Sequence[PageQuality], floor: float) -> list[PageQuality]:
    """The pages whose score is under the floor."""
    return [p for p in pages if p.score < floor]


def render(pages: Sequence[PageQuality], floor: float) -> str:
    """Format the report, marking the pages to review."""
    if not pages:
        return "No stored text was read by OCR."
    lines = ["OCR quality by page (text read from pictures and scans)", ""]
    for p in pages:
        flag = "  review: check against the page image" if p.score < floor else ""
        lines.append(f"  {p.doc_id:<28} p.{p.page:<4} {p.score:.2f}  {p.words:>5} words in {p.chunks} chunk(s){flag}")
    weak = below(pages, floor)
    lines += ["", f"{len(pages)} page(s), {len(weak)} below {floor:.2f}"]
    return "\n".join(lines)
