"""Plain-text views of search results and the index run."""

from __future__ import annotations

from collections.abc import Sequence

from kg_poc.docint.search.indexing import IndexReport
from kg_poc.docint.search.model import Hit


def index_summary(report: IndexReport) -> str:
    """Format a summary of the indexes."""
    return (
        f"embedded {report.embedded} chunks with {report.model} ({report.dimensions} dimensions); "
        f"{report.skipped_hidden} hidden chunks left out"
    )


def hits_table(query: str, mode: str, hits: Sequence[Hit]) -> str:
    """Format the hits as a table."""
    lines = [f"{len(hits)} result(s) for {query!r} ({mode})"]
    for i, h in enumerate(hits, start=1):
        found = ", ".join(f"{name} #{rank}" for name, rank in h.sources)
        lines.append(f"{i}. {h.chunk.doc_id} p.{h.chunk.page}  <{h.chunk.context_line}>  score {h.score:.4f}")
        if found:
            lines.append(f"   found by: {found}")
        lines.append("   " + h.chunk.text.replace("\n", " ")[:120])
    return "\n".join(lines)
