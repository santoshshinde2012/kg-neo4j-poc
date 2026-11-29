"""One figure per stage of the flow guides: what goes in, the boxes of the stage, what comes out.

The boxes use the same names and icons as the stage map, so a reader can find a stage in the overview and open its
guide. Rules as everywhere: no stage numbers, no text on connectors, Tabler icons, Inter labels.
"""

from __future__ import annotations

import itertools
from collections.abc import Callable
from dataclasses import dataclass

from .canvas import Box, Canvas
from .theme import CARD_H, Theme

PITCH = CARD_H + 12
HEADER = 44
PAD = 20
CARD_W = 188
GAP = 52
IO_W = 176


@dataclass(frozen=True, slots=True)
class Card:
    label: str
    icon: str
    tone: str = "neutral"


@dataclass(frozen=True, slots=True)
class StageSpec:
    panel: str
    inputs: tuple[Card, ...]
    steps: tuple[Card, ...]
    outputs: tuple[Card, ...]
    chain: bool  # True when each box feeds the next; False when the boxes work side by side
    description: str


def _column(c: Canvas, x: float, cards: tuple[Card, ...], height: float) -> list[Box]:
    top = (height - (len(cards) * PITCH - 12)) / 2
    boxes = []
    for i, card in enumerate(cards):
        box = Box(x, top + i * PITCH, IO_W, CARD_H)
        c.card(box, card.label, card.icon, card.tone)
        boxes.append(box)
    return boxes


def stage_figure(spec: StageSpec) -> Callable[[Theme], Canvas]:
    def build(t: Theme) -> Canvas:
        rows = max(len(spec.steps), len(spec.inputs), len(spec.outputs))
        height = HEADER + rows * PITCH - 12 + PAD
        xp = IO_W + GAP
        panel_w = CARD_W + 2 * PAD
        xo = xp + panel_w + GAP
        c = Canvas(xo + IO_W, height, t, label=spec.description)
        panel_h = HEADER + len(spec.steps) * PITCH - 12 + PAD
        panel_y = (height - panel_h) / 2
        panel = Box(xp, panel_y, panel_w, panel_h)
        c.cluster(panel, spec.panel)
        steps = []
        for i, card in enumerate(spec.steps):
            box = Box(xp + PAD, panel_y + HEADER + i * PITCH, CARD_W, CARD_H)
            c.card(box, card.label, card.icon, card.tone)
            steps.append(box)
        ins = _column(c, 0, spec.inputs, height)
        outs = _column(c, xo, spec.outputs, height)
        mid = panel_y + panel_h / 2
        for box in ins:
            c.arrow([(box.right, box.cy), (panel.x, mid if len(ins) == 1 else box.cy)])
        for box in outs:
            c.arrow([(panel.right, mid if len(outs) == 1 else box.cy), (box.x, box.cy)])
        if spec.chain:
            for a, b in itertools.pairwise(steps):
                c.arrow([(a.cx, a.bottom), (b.cx, b.y)])
        return c

    return build


_PDF = Card("Mixed PDF", "pdf")
_CONTRACT = Card("Contract", "markdown")

SPECS: dict[str, StageSpec] = {
    "flow-business-sources": StageSpec(
        "Business sources",
        (_PDF, _CONTRACT),
        (
            Card("PPT", "source-ppt"),
            Card("PDF", "pdf"),
            Card("DOCX, DOC", "source-docx"),
            Card("Excel", "source-xls"),
            Card("Text", "source-text"),
            Card("CSV, JSON, XML", "source-data"),
            Card("HTML, MD", "source-html"),
        ),
        (Card("Files to check", "files"),),
        False,
        "The mixed PDF and the contract come in as business sources; each of the seven kinds of source is a box, and "
        "the files go on to intake.",
    ),
    "flow-intake": StageSpec(
        "Intake",
        (Card("Files to check", "files"),),
        (
            Card("Detect type", "detect-type"),
            Card("Malware scan", "malware", "warn"),
            Card("Capture ACL", "capture-acl"),
        ),
        (Card("Accepted file", "pass"), Card("Review item", "held", "warn")),
        True,
        "Files go through three checks in order: detect the true type, scan for malware, capture the access rules. "
        "A file comes out accepted or as an item for review.",
    ),
    "flow-content-extraction": StageSpec(
        "Content extraction",
        (Card("Accepted file", "pass"),),
        (
            Card("Text and layout", "layout"),
            Card("Equations", "equation"),
            Card("Forms", "form"),
            Card("Images", "image"),
            Card("Charts", "chart"),
            Card("OCR", "ocr"),
            Card("Tables", "tables"),
        ),
        (Card("Typed blocks", "property"),),
        False,
        "An accepted file is read by one reader. Text and layout, equations, forms, images, charts, OCR and tables "
        "come out as typed blocks with their page and box.",
    ),
    "flow-understanding": StageSpec(
        "Understanding",
        (Card("Typed blocks", "property"),),
        (
            Card("Vision model", "vision", "accent"),
            Card("Unified doc model", "unified-model", "accent"),
            Card("Chunking", "chunking"),
            Card("PII redaction", "pii", "warn"),
        ),
        (Card("Masked chunks", "passage"),),
        True,
        "Typed blocks pass through the vision model for pictures, become one unified document model, are cut into "
        "chunks with a where-am-I line, and have personal data masked.",
    ),
    "flow-graph-building": StageSpec(
        "Graph building",
        (Card("Masked chunks", "passage"),),
        (
            Card("Ontology", "ontology"),
            Card("Entities and relations", "entities"),
            Card("Entity resolution", "resolve"),
            Card("Communities and reports", "communities"),
        ),
        (Card("Entity graph", "graph", "accent"),),
        True,
        "The ontology says what may be extracted; entities and relations are found in the chunks, duplicates are "
        "resolved, and communities are summarized into reports.",
    ),
    "flow-knowledge-stores": StageSpec(
        "Knowledge stores",
        (Card("Chunks", "passage"), Card("Entity graph", "graph", "accent")),
        (
            Card("Knowledge graph", "graph", "accent"),
            Card("Vector index", "vector"),
            Card("Provenance and versions", "version"),
            Card("Keyword index", "indexes"),
        ),
        (Card("Neo4j database", "database"),),
        False,
        "Chunks and the entity graph are kept in four stores inside one Neo4j database: the knowledge graph, the "
        "vector index, provenance with versions, and the keyword index.",
    ),
    "flow-use-and-operate": StageSpec(
        "Use and operate",
        (Card("Question", "question"),),
        (
            Card("Hybrid retrieval", "hybrid"),
            Card("LLM answers with citations", "cited-answer", "ok"),
            Card("Business users", "roles"),
            Card("Monitoring and re-ingest", "monitor"),
        ),
        (Card("Cited answer", "answer"),),
        True,
        "A question goes through hybrid retrieval to an answer with citations and a rung label, reaches business "
        "users with feedback buttons, and is watched by monitoring, which also drives re-ingest.",
    ),
}

FLOW_FIGURES: dict[str, Callable[[Theme], Canvas]] = {name: stage_figure(spec) for name, spec in SPECS.items()}
