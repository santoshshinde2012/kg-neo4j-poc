"""Counting and listing by query.

A planner writes a read-only query from a template, a guard checks it before it runs, and the evidence is the rows
with the chunk each came from. The model never writes the database.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from kg_poc.docint.access import Scope
from kg_poc.docint.graph.ports import GraphReader
from kg_poc.docint.graph.resolution.names import clean_name
from kg_poc.docint.ports import DocReader
from kg_poc.docint.qa.catalog import DocCatalog
from kg_poc.docint.qa.graph_walk import entities_in, group_ids, visible_entities
from kg_poc.docint.qa.model import AskContext, Evidence, EvidenceItem
from kg_poc.docint.qa.ports import CypherError, CypherPlan, CypherPlanner, CypherRunner

MAX_ROWS = 100
TIMEOUT_S = 5.0

READ_LABELS = frozenset({"Entity", "Mention", "Chunk", "Section", "Document", "Table", "Figure", "Form"})
READ_RELATIONSHIPS = frozenset(
    {
        "PARTY_TO",
        "SUPPLIES",
        "HAS_CLAUSE",
        "HAS_OBLIGATION",
        "GOVERNED_BY",
        "RELATED_TO",
        "LOCATED_IN",
        "SAME_AS",
        "HAS_MENTION",
        "RESOLVES_TO",
        "REFERS_TO",
        "HAS_SECTION",
        "HAS_CHUNK",
        "NEXT",
    }
)
_WRITE_WORDS = re.compile(
    r"\b(CREATE|MERGE|DELETE|DETACH|SET|REMOVE|DROP|CALL|LOAD|FOREACH|INDEX|CONSTRAINT|GRANT|DENY|REVOKE|USE|"
    r"START|STOP|COPY|INSERT|UPSERT|TERMINATE|SHOW|ALTER|RENAME|ENABLE|DEALLOCATE)\b",
    re.IGNORECASE,
)
_STRINGS = re.compile(r"'(?:[^'\\]|\\.)*'|\"(?:[^\"\\]|\\.)*\"")
_NODE_LABELS = re.compile(r"\(\s*\w*\s*((?::\w+)+)")
_REL_TYPES = re.compile(r"\[\s*\w*\s*:\s*([\w|]+)")
_LIMIT = re.compile(r"\bLIMIT\s+(\d+)\s*$", re.IGNORECASE)


class CypherRejectedError(CypherError):
    """The guard refused a query. Nothing was sent to the database."""


class CypherGuard:
    """Checks a query before it runs: one read-only statement, known labels and relationships, a bounded result."""

    def __init__(self, max_rows: int = MAX_ROWS) -> None:
        """Create the Cypher guard."""
        self._max_rows = max_rows

    @staticmethod
    def _known_names(bare: str) -> None:
        """Check that every label and relation in the query exists in the ontology."""
        for group in _NODE_LABELS.findall(bare):
            for label in (x for x in group.split(":") if x):
                if label not in READ_LABELS:
                    raise CypherRejectedError(f"label '{label}' is not on the allow-list")
        for group in _REL_TYPES.findall(bare):
            for rel in group.split("|"):
                if rel not in READ_RELATIONSHIPS:
                    raise CypherRejectedError(f"relationship '{rel}' is not on the allow-list")

    def check(self, text: str) -> str:
        """Returns the query to run (with a LIMIT added if there was none) or raises CypherRejectedError."""
        body = text.strip().rstrip(";").strip()
        bare = _STRINGS.sub("''", body)
        if ";" in bare:
            raise CypherRejectedError("more than one statement")
        if not re.match(r"MATCH\b", bare, re.IGNORECASE):
            raise CypherRejectedError("a query must start with MATCH")
        if "//" in bare or "/*" in bare:
            raise CypherRejectedError("comments are not allowed")
        if (word := _WRITE_WORDS.search(bare)) is not None:
            raise CypherRejectedError(f"'{word.group(0).upper()}' is not allowed in a read-only query")
        self._known_names(bare)
        if re.search(r"\[[^\]]*\*", bare):
            raise CypherRejectedError("variable-length paths are not allowed")
        limit = _LIMIT.search(bare)
        if limit is None:
            return f"{body} LIMIT {self._max_rows}"
        if int(limit.group(1)) > self._max_rows:
            raise CypherRejectedError(f"LIMIT is above {self._max_rows}")
        return body


@dataclass(frozen=True, slots=True)
class QueryPlan:
    """A fixed query with its parameters, ready for the read-only runner."""

    text: str
    params: Mapping[str, Any]
    template: str
    describe: str


_TYPE_WORDS = {
    "vendor": "Organization",
    "supplier": "Organization",
    "organization": "Organization",
    "company": "Organization",
    "companies": "Organization",
    "contract": "Contract",
    "agreement": "Contract",
    "product": "Product",
    "polic": "Policy",
    "obligation": "Obligation",
    "clause": "Clause",
    "person": "Person",
    "people": "Person",
    "project": "Project",
    "regulation": "Regulation",
}
_CONTRACTS_OF = (
    "MATCH (o:Entity)-[f:PARTY_TO]-(c:Entity) WHERE o.id IN $ids AND c.type = 'Contract' AND f.doc_id IN $docs "
    "RETURN DISTINCT c.name AS name, f.chunk_id AS chunk_id ORDER BY name, chunk_id LIMIT 100"
)
_CONTRACTS_OF_LOOSE = (
    "MATCH (o:Entity)-[f:PARTY_TO]-(c:Entity) WHERE any(n IN o.clean_names WHERE n CONTAINS $text) "
    "AND c.type = 'Contract' AND f.doc_id IN $docs "
    "RETURN DISTINCT c.name AS name, f.chunk_id AS chunk_id ORDER BY name, chunk_id LIMIT 100"
)
_CONTRACTS_WITH_PRODUCT = (
    "MATCH (o:Entity)-[f:PARTY_TO]-(c:Entity) WHERE o.id IN $ids AND c.type = 'Contract' AND f.doc_id IN $docs "
    "MATCH (m:Mention) WHERE m.entity_id IN $other_ids AND m.doc_id = f.doc_id "
    "RETURN DISTINCT c.name AS name, m.chunk_id AS chunk_id ORDER BY name, chunk_id LIMIT 100"
)
# An entity is visible when a document the requester may read mentions it, or mentions an alias merged into it.
# Two EXISTS rather than one with OR, so each finds its mentions through the mention_entity index.
_SEEN = (
    "(EXISTS { MATCH (v:Mention) WHERE v.entity_id = e.id AND v.doc_id IN $docs } OR "
    "EXISTS { MATCH (a:Entity) WHERE a.merged_into = e.id "
    "MATCH (v:Mention) WHERE v.entity_id = a.id AND v.doc_id IN $docs })"
)
_LIST_TYPE = (
    f"MATCH (e:Entity) WHERE e.type = $type AND e.merged_into = '' AND {_SEEN} "
    "OPTIONAL MATCH (m:Mention) WHERE m.entity_id = e.id AND m.doc_id IN $docs "
    "RETURN e.name AS name, min(m.chunk_id) AS chunk_id ORDER BY name, chunk_id LIMIT 100"
)
_BY_TYPE = (
    f"MATCH (e:Entity) WHERE e.merged_into = '' AND {_SEEN} "
    "RETURN e.type AS name, count(e) AS n ORDER BY n DESC, name LIMIT 100"
)


@dataclass(slots=True)
class RuleCypherPlanner:
    """Plans from templates. It needs the graph only to find which entities the question names."""

    graph: GraphReader

    def plan(self, question: str, scope: Scope) -> CypherPlan | None:
        """Turn a counting question into a fixed query over what the scope may see, or return None."""
        build = self.graph.load()
        named = entities_in(question, build, visible_entities(build, scope))
        orgs = [e for e in named if e.label == "Organization"]
        products = [e for e in named if e.label == "Product"]
        wants = self._type_for(question)
        if re.search(r"\b(each|per|every) (type|kind|class)|by (type|kind|class)\b", question, re.IGNORECASE):
            return QueryPlan(_BY_TYPE, {}, "by_type", "things in the graph, by type")
        if orgs and products and wants == "Contract":
            ids = sorted(group_ids(build, orgs[0].id))
            other = sorted(group_ids(build, products[0].id))
            return QueryPlan(
                _CONTRACTS_WITH_PRODUCT,
                {"ids": ids, "other_ids": other},
                "contracts_with_product",
                f"contracts with {orgs[0].name} that also mention {products[0].name}",
            )
        if orgs and wants == "Contract":
            return QueryPlan(
                _CONTRACTS_OF,
                {"ids": sorted(group_ids(build, orgs[0].id)), "text": clean_name(orgs[0].name)},
                "contracts_of",
                f"contracts that {orgs[0].name} is party to",
            )
        if wants:
            return QueryPlan(_LIST_TYPE, {"type": wants}, "list_type", f"things of type {wants}")
        return None

    def revise(self, plan: CypherPlan, problem: str) -> CypherPlan | None:  # noqa: ARG002
        """A different plan after a failure or an empty result, or None when there is nothing left to try."""
        if plan.template == "contracts_of":
            return QueryPlan(_CONTRACTS_OF_LOOSE, {"text": plan.params["text"]}, "contracts_of_loose", plan.describe)
        return None

    @staticmethod
    def _type_for(question: str) -> str | None:
        """Return the entity type the question asks about."""
        lowered = question.lower()
        for word, label in _TYPE_WORDS.items():
            if word in lowered:
                return label
        return None


class CountingHandler:
    """Plan, guard, run, and on an empty or failed result try one revised plan. Rows become evidence with sources."""

    path = "counting"

    def __init__(
        self, docs: DocReader, planner: CypherPlanner, runner: CypherRunner | None, guard: CypherGuard | None = None
    ) -> None:
        """Create the counting handler."""
        self._docs = docs
        self._planner = planner
        self._runner = runner
        self._guard = guard or CypherGuard()

    def gather(self, question: str, ctx: AskContext) -> Evidence:
        """Gather evidence for the question along this path."""
        if self._runner is None:
            return Evidence(notes=("there is no database to count in",), searched=("the graph (query)",))
        plan = self._planner.plan(question, ctx.scope)
        if plan is None:
            return Evidence(notes=("no query template fits this question",), searched=("the graph (query)",))
        docs = sorted(ctx.scope.allowed)
        rows, notes = self._attempt(self._runner, plan, docs)
        if not rows:
            revised = self._planner.revise(plan, notes[-1] if notes else "no rows")
            if revised is not None:
                notes.append("the first query found nothing, so a looser one was tried")
                plan = revised
                rows, more = self._attempt(self._runner, plan, docs)
                notes += more
        catalog = DocCatalog(self._docs, ctx.as_of, ctx.scope)
        return Evidence(tuple(self._items(plan, rows, catalog)), tuple(notes), (f"the graph (query: {plan.template})",))

    def _attempt(
        self, runner: CypherRunner, plan: CypherPlan, docs: list[str]
    ) -> tuple[list[dict[str, Any]], list[str]]:
        """Run the planned query, bound to the documents the requester may read, and return its rows or the error."""
        try:
            if "$docs" not in plan.text:
                raise CypherRejectedError("the query does not limit itself to the documents the requester may read")
            text = self._guard.check(plan.text)
            return runner.run(text, {**plan.params, "docs": docs}, timeout_s=TIMEOUT_S, max_rows=MAX_ROWS), []
        except CypherError as exc:
            return [], [f"the query was not run or failed: {exc}"]

    @staticmethod
    def _items(plan: CypherPlan, rows: list[dict[str, Any]], catalog: DocCatalog) -> list[EvidenceItem]:
        """Turn query rows into evidence items."""
        names: dict[str, dict[str, Any]] = {}
        for row in rows:
            names.setdefault(str(row["name"]), row)
        if not names:
            return []
        chunks = catalog.chunks(catalog.valid) if names else {}
        out = []
        listing = "; ".join(f"{n} ({r['n']})" if "n" in r else n for n, r in names.items())
        out.append(EvidenceItem(kind="count", text=f"{len(names)} {plan.describe}: {listing}"))
        for name, row in names.items():
            chunk = chunks.get(row.get("chunk_id") or "")
            if chunk is None:
                continue
            out.append(catalog.item_for_chunk(chunk, kind="count_row", text=name))
        return out
