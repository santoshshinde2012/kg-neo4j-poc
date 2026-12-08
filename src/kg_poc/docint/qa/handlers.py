"""One handler per path. Each gathers evidence and nothing else; deciding and writing happen after."""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import replace

from kg_poc.docint.graph.model import Fact, GraphBuild
from kg_poc.docint.graph.ports import GraphReader
from kg_poc.docint.model import Artifact
from kg_poc.docint.ports import DocReader
from kg_poc.docint.qa.catalog import DocCatalog
from kg_poc.docint.qa.graph_walk import entities_in, visible_entities, walk
from kg_poc.docint.qa.model import AskContext, Evidence, EvidenceItem
from kg_poc.docint.qa.ports import CommunityLookup
from kg_poc.docint.qa.terms import support, terms
from kg_poc.docint.search.model import Hit, tokens
from kg_poc.docint.search.service import SearchService

HITS = 5


def _hits_to_items(catalog: DocCatalog, hits: Sequence[Hit]) -> list[EvidenceItem]:
    """Turn search hits into evidence items."""
    return [catalog.item_for_chunk(h.chunk, score=h.score) for h in hits]


class SimpleFactHandler:
    """Handler for the simple fact path."""

    path = "simple_fact"

    def __init__(self, docs: DocReader, search: SearchService, mode: str = "rerank") -> None:
        """Create the simple fact handler."""
        self._docs = docs
        self._search = search
        self._mode = mode

    def gather(self, question: str, ctx: AskContext) -> Evidence:
        """Gather evidence for the question along this path."""
        hits = self._search.search(question, mode=self._mode, limit=HITS, as_of=ctx.as_of, scope=ctx.scope)
        catalog = DocCatalog(self._docs, ctx.as_of, ctx.scope)
        return Evidence(tuple(_hits_to_items(catalog, hits)), searched=(f"documents ({self._mode} search)",))


class LinkedHandler:
    """Search, then follow the facts around the entities the question and the best chunks mention."""

    path = "linked"

    def __init__(self, docs: DocReader, search: SearchService, graph: GraphReader) -> None:
        """Create the linked handler."""
        self._docs = docs
        self._search = search
        self._graph = graph

    def gather(self, question: str, ctx: AskContext) -> Evidence:
        """Gather evidence for the question along this path."""
        hits = self._search.search(question, mode="hybrid", limit=HITS, as_of=ctx.as_of, scope=ctx.scope)
        catalog = DocCatalog(self._docs, ctx.as_of, ctx.scope)
        items = _hits_to_items(catalog, hits)
        build = self._graph.load()
        searched = ["documents (hybrid search)"]
        notes: list[str] = []
        if not build.entities:
            return Evidence(tuple(items), ("the entity graph is empty (run docs graph build)",), tuple(searched))
        visible = visible_entities(build, ctx.scope)
        start = {e.id for e in entities_in(question, build, visible)}
        top = {h.chunk.id for h in hits[:3]}
        start |= {m.entity_id for m in build.mentions if m.chunk_id in top and m.label in _HUBS}
        result = walk(build, start, valid_docs=catalog.valid, scope=ctx.scope)
        searched.append(f"the entity graph ({len(start)} starting entities, up to 2 steps)")
        chunks = catalog.chunks(catalog.valid)
        names = {e.id: e.name for e in build.entities}
        wanted = terms(question)
        facts: list[EvidenceItem] = []
        for f in result.facts:
            chunk = chunks.get(f.chunk_id)
            if chunk is None:
                continue
            verb = fact_verb(f)
            text = f'{names.get(f.source_id, "?")} {verb} {names.get(f.target_id, "?")} ("{f.sentence}")'
            item = catalog.item_for_chunk(chunk, kind="fact", text=text, score=f.confidence)
            facts.append(replace(item, low_confidence=f.low_confidence))
        facts.sort(key=lambda i: (-support(wanted, i.text), -i.score, i.text))
        items = facts[:HITS] + items
        notes += [f"the links of '{n}' were cut at the limit of 25" for n in result.truncated]
        items += self._references(hits, build, catalog)
        return Evidence(tuple(_dedupe(items)), tuple(notes), tuple(searched))

    @staticmethod
    def _references(hits: Sequence[Hit], build: GraphBuild, catalog: DocCatalog) -> list[EvidenceItem]:
        """Follow cross-references from the hits to more evidence."""
        wanted = {h.chunk.id: h for h in hits}
        out: list[EvidenceItem] = []
        for ref in build.refs:
            if ref.chunk_id not in wanted:
                continue
            target = next((c for c in catalog.chunks(catalog.valid).values() if c.section_id == ref.section_id), None)
            if target is not None and target.doc_id in catalog.valid:
                out.append(catalog.item_for_chunk(target, kind="reference", text=f"{ref.text} says: {target.text}"))
        return out


_VERBS = {
    "PARTY_TO": "is party to",
    "SUPPLIES": "supplies",
    "HAS_CLAUSE": "has the clause",
    "HAS_OBLIGATION": "has the obligation",
    "GOVERNED_BY": "is governed by",
    "RELATED_TO": "is related to",
    "LOCATED_IN": "is located in",
}


def fact_verb(f: Fact) -> str:
    """The words for a fact in an answer.

    Dual read while the graph moves to ontology docint/2: the old shape, RELATED_TO {type: 'located_in'}, reads the
    same as the new LOCATED_IN, so an answer does not change with the shape. Contracting removes the first branch.
    """
    if f.type == "RELATED_TO" and f.related_kind == "located_in":
        return _VERBS["LOCATED_IN"]
    return _VERBS.get(f.type, f.type)


_HUBS = ("Organization", "Contract", "Policy", "Project", "Product", "Person")


def _dedupe(items: list[EvidenceItem]) -> list[EvidenceItem]:
    """Drop duplicate evidence items."""
    seen: set[tuple[str, str]] = set()
    out = []
    for i in items:
        key = (i.chunk_id, i.text)
        if key not in seen:
            seen.add(key)
            out.append(i)
    return out


_AGGREGATES = (
    ("total", "sum"),
    ("sum", "sum"),
    ("average", "average"),
    ("maximum", "max"),
    ("highest", "max"),
    ("most", "max"),
    ("minimum", "min"),
    ("lowest", "min"),
    ("cheapest", "min"),
)


def _names_row(label: str, wanted: set[str]) -> bool:
    """Return whether the question names the row.

    Sharing a word is not enough: the letters and digits that tell one product from another (the X in Widget-X)
    must be in the question too, or a question about Widget-Z would read the row of Widget-X.
    """
    own = set(tokens(label))
    if not wanted & own:
        return False
    return all(t in wanted for t in own if len(t) <= 2 or any(c.isdigit() for c in t))


def _matches(rows: list[list[str]], wanted: set[str]) -> bool:
    """Return whether a table has a row or a column the question names."""
    return any(wanted & set(tokens(h)) for h in rows[0][1:]) or any(_names_row(r[0], wanted) for r in rows[1:])


def _number(cell: str) -> float | None:
    """Parse a table cell as a number, or return None."""
    try:
        return float(cell.replace(",", ""))
    except ValueError:
        return None


class SheetHandler:
    """Reads numbers straight from the stored table: the row named in the question, the column it asks for."""

    path = "sheet"

    def __init__(self, docs: DocReader) -> None:
        """Create the sheet handler."""
        self._docs = docs

    def gather(self, question: str, ctx: AskContext) -> Evidence:
        """Gather evidence for the question along this path."""
        catalog = DocCatalog(self._docs, ctx.as_of, ctx.scope)
        wanted = set(tokens(question))
        items: list[EvidenceItem] = []
        for doc_id in sorted(catalog.valid):
            for art in self._docs.artifacts(doc_id):
                rows = art.data.get("rows") if art.kind == "Table" else None
                if not isinstance(rows, list) or len(rows) < 2:
                    continue
                items += self._read(catalog, art, rows, wanted)
        ctx.scope.deny("table", self._withheld(ctx, wanted))
        return Evidence(tuple(items[: HITS * 2]), searched=("tables (read directly)",))

    def _withheld(self, ctx: AskContext, wanted: set[str]) -> list[str]:
        """Ids of tables in unreadable documents that would have matched the question. For the audit trail only."""
        out: list[str] = []
        for doc_id in sorted(ctx.scope.denied):
            for art in self._docs.artifacts(doc_id):
                rows = art.data.get("rows") if art.kind == "Table" else None
                if isinstance(rows, list) and len(rows) >= 2 and _matches(rows, wanted):
                    out.append(art.id)
        return out

    def _read(self, catalog: DocCatalog, art: Artifact, rows: list[list[str]], wanted: set[str]) -> list[EvidenceItem]:
        """Read the wanted cells from a sheet."""
        header = rows[0]
        columns = [i for i, h in enumerate(header) if i > 0 and wanted & set(tokens(h))]
        body = [r for r in rows[1:] if _names_row(r[0], wanted)]
        out: list[EvidenceItem] = []
        title = ", ".join(header)
        for r in body:
            for c in columns:
                out.append(catalog.item_for_artifact(art, f"{r[0]}, {header[c]}: {r[c]} (table with columns {title})"))
        question_text = " ".join(sorted(wanted))
        for word, how in _AGGREGATES:
            if word in question_text.split() and columns and not body:
                out += self._aggregate(catalog, art, rows, columns[0], how)
        return out

    @staticmethod
    def _aggregate(
        catalog: DocCatalog, art: Artifact, rows: list[list[str]], column: int, how: str
    ) -> list[EvidenceItem]:
        """Total, average or count a sheet column."""
        values = [(r[0], _number(r[column])) for r in rows[1:] if _number(r[column]) is not None]
        if not values:
            return []
        nums = [v for _, v in values if v is not None]
        if how == "sum":
            text = f"Total of {rows[0][column]}: {sum(nums):g} over {len(nums)} rows"
        elif how == "average":
            text = f"Average of {rows[0][column]}: {sum(nums) / len(nums):g} over {len(nums)} rows"
        elif how == "max":
            label, value = max(values, key=lambda t: t[1] or 0.0)
            text = f"Highest {rows[0][column]}: {label} at {value:g}"
        else:
            label, value = min(values, key=lambda t: t[1] or 0.0)
            text = f"Lowest {rows[0][column]}: {label} at {value:g}"
        return [catalog.item_for_artifact(art, text)]


class BigPictureHandler:
    """Community summaries answer whole-collection questions. With none built, there is no evidence."""

    path = "big_picture"

    def __init__(self, communities: CommunityLookup | None = None) -> None:
        """Create the big picture handler."""
        self._communities = communities

    def gather(self, question: str, ctx: AskContext) -> Evidence:
        """Gather evidence for the question along this path."""
        if self._communities is None:
            return Evidence(notes=("no community summaries have been built",), searched=("community summaries",))
        items = tuple(
            EvidenceItem(kind="community", text=f"{title}: {summary}", section=title)
            for title, summary in self._communities.summaries(question, HITS, ctx.scope)
        )
        return Evidence(items, searched=("community summaries",))


_WORDS = re.compile(r"\w+")
