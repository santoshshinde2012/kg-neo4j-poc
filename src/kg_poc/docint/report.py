"""Plain-text views of a corpus build and of what the store holds."""

from __future__ import annotations

from collections.abc import Sequence

from kg_poc.docint.integrity import RULES
from kg_poc.docint.model import Chunk, CorpusBuild, DocumentRecord
from kg_poc.docint.ops.principals import warning_lines


def _valid(d: DocumentRecord) -> str:
    """Format a document's validity dates."""
    return f"valid {d.valid_from or 'always'} to {d.valid_to or 'now'}"


def ingest_summary(
    build: CorpusBuild,
    counts: dict[str, int],
    next_links: int,
    problems: Sequence[str],
    unresolved: Sequence[str] = (),
) -> str:
    """Format a summary of an ingest."""
    lines = [f"documents read: {len(build.documents)}, sent to review: {len(build.rejected)}"]
    for d in build.documents:
        sections = sum(s.doc_id == d.id for s in build.sections)
        chunks = sum(c.doc_id == d.id for c in build.chunks)
        arts = sum(a.doc_id == d.id for a in build.artifacts)
        lines.append(
            f"  {d.id:<22} {d.doc_type:<5} {_valid(d):<34} {sections} sections, {chunks} chunks, {arts} artifacts"
        )
    lines.extend(f"  review: {r.path} [{r.stage}]: {r.reason}" for r in build.rejected)
    lines.extend(f"  review: {r.doc_id}: {r.reason}" for r in build.review)
    lines.extend(f"  note: {n}" for n in build.notes)
    lines.append("store: " + ", ".join(f"{label} {n}" for label, n in counts.items()) + f", NEXT {next_links}")
    lines.append(f"integrity: ok ({len(RULES)} rules)" if not problems else f"integrity: {len(problems)} problem(s)")
    lines.extend(f"  - {p}" for p in problems)
    lines.extend(warning_lines(unresolved))
    return "\n".join(lines)


def documents_table(docs: Sequence[DocumentRecord], as_of: str | None) -> str:
    """Format the documents as a table."""
    head = f"documents valid on {as_of}: {len(docs)}" if as_of else f"documents: {len(docs)}"
    return "\n".join([head, *(f"  {d.id:<22} {d.title}  ({_valid(d)})" for d in docs)])


def document_detail(doc: DocumentRecord, chunks: Sequence[Chunk]) -> str:
    """Format everything known about one document."""
    lines = [f"{doc.id}  {doc.title}  ({_valid(doc)}, parser {doc.parser}, sha256 {doc.sha256[:12]})"]
    if doc.acl:
        lines.append(f"  source access rules (enforced on every question): {', '.join(doc.acl)}")
    if doc.pii_masked:
        lines.append("  masked before indexing: " + ", ".join(f"{n} {k}" for k, n in sorted(doc.pii_masked.items())))
    for c in chunks:
        flag = " [hidden]" if c.hidden else ""
        lines.append(f"  {c.id.split(':')[-1]} p.{c.page} {c.kind}{flag}  <{c.context_line}>")
        lines.append("      " + c.text.replace("\n", " ")[:110])
    return "\n".join(lines)
