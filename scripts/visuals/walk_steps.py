"""One small figure per step of the document walkthrough (docs/document-walkthrough.md): what goes in, what the step
does, what comes out. Same look as the flow guides' stage figures."""

from __future__ import annotations

from collections.abc import Callable

from .canvas import Canvas
from .flow_stage import Card, StageSpec, stage_figure
from .theme import Theme

WALK_SPECS: dict[str, StageSpec] = {
    "walk-start": StageSpec(
        "Start",
        (Card("Docker", "container"),),
        (Card("Neo4j up", "database", "accent"), Card("Schema ready", "constraints")),
        (Card("Empty database", "database"),),
        True,
        "Docker starts Neo4j and the schema is created, which leaves an empty database ready for documents.",
    ),
    "walk-ingest": StageSpec(
        "Ingest",
        (Card("PDF", "pdf"), Card("Markdown", "markdown")),
        (Card("Front door", "detect-type"), Card("Readers", "layout"), Card("Chunking", "chunking")),
        (Card("Chunks in Neo4j", "graph", "accent"),),
        True,
        "A PDF and a Markdown file go through the front door and readers, are cut into chunks and stored in Neo4j.",
    ),
    "walk-graph": StageSpec(
        "Build the graph",
        (Card("Chunks", "passage"),),
        (Card("Entities", "entities"), Card("Resolution", "resolve"), Card("Communities", "communities")),
        (Card("Entity graph", "graph", "accent"),),
        True,
        "Entities and relations are found in the chunks, duplicates are merged, and communities are grouped.",
    ),
    "walk-index": StageSpec(
        "Index",
        (Card("Chunks", "passage"),),
        (Card("Embed", "vector"), Card("Keyword index", "indexes")),
        (Card("Searchable chunks", "full-text", "accent"),),
        False,
        "Every chunk is embedded and indexed by keyword, so a question can find it by words and by similarity.",
    ),
    "walk-answer": StageSpec(
        "Ask",
        (Card("Question", "question"),),
        (Card("Route", "hybrid"), Card("Retrieve", "full-text"), Card("Check claims", "support")),
        (Card("ANSWER", "cited-answer", "ok"),),
        True,
        "A question is routed, evidence is found, its claims are checked against the text and a cited answer returns.",
    ),
    "walk-warning": StageSpec(
        "Ask",
        (Card("Question", "question"),),
        (Card("Route", "hybrid"), Card("Retrieve", "full-text"), Card("Thin fit", "needs-context", "warn")),
        (Card("ANSWER WITH A WARNING", "needs-context", "warn"),),
        True,
        "Evidence is found but only part of the question's words appear in it, so the answer carries a warning.",
    ),
    "walk-partial": StageSpec(
        "Ask",
        (Card("Two-part question", "question"),),
        (Card("Route", "hybrid"), Card("Find each part", "full-text"), Card("One part missing", "held", "warn")),
        (Card("PARTIAL ANSWER", "held", "warn"),),
        True,
        "One part of the question is found and cited, the other part is named as not found.",
    ),
    "walk-decline": StageSpec(
        "Ask",
        (Card("Question", "question"),),
        (Card("Route", "hybrid"), Card("Retrieve", "full-text"), Card("Nothing supports it", "not-found", "warn")),
        (Card("COULD NOT ANSWER", "not-found", "warn"),),
        True,
        "Nothing in the documents supports an answer, so the system declines, says why, and shows related items.",
    ),
    "walk-neo4j": StageSpec(
        "Look in Neo4j",
        (Card("Cypher", "node"),),
        (Card("Lexical graph", "graph"), Card("Entity graph", "entities"), Card("Communities", "communities")),
        (Card("Browser snapshots", "image", "accent"),),
        False,
        "Neo4j Browser shows the lexical graph, the entity graph with its merged organization, and the communities.",
    ),
}

WALK_FIGURES: dict[str, Callable[[Theme], Canvas]] = {k: stage_figure(v) for k, v in WALK_SPECS.items()}
