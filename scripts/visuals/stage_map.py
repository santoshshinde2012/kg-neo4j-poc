"""The stage map: business sources, intake, content extraction, understanding, graph building, knowledge stores and
use, drawn left to right and matching the stage checklist in docs/article-coverage.md box for box.

Rules as everywhere: no title, no stage numbers, no text on connectors, Tabler icons, Inter labels.
"""

from __future__ import annotations

from .canvas import Box, Canvas
from .theme import CARD_H, Theme

PITCH = CARD_H + 12
HEADER = 44
PAD = 20
CARD_W = 156
PANEL_W = CARD_W + 2 * PAD
GAP = 36
SLOTS = 7
HEIGHT = HEADER + SLOTS * PITCH - 12 + PAD


def _y(slot: int) -> float:
    return HEADER + slot * PITCH


def _panel(c: Canvas, x: float, first: int, last: int, label: str, w: float = PANEL_W) -> Box:
    box = Box(x, _y(first) - HEADER, w, _y(last) + CARD_H + PAD - (_y(first) - HEADER))
    c.cluster(box, label)
    return box


def _cards(c: Canvas, panel: Box, first: int, items: list[tuple[str, str, str]], x: float | None = None) -> list[Box]:
    boxes = []
    for i, (label, icon, tone) in enumerate(items):
        box = Box(x if x is not None else panel.x + PAD, _y(first + i), CARD_W, CARD_H)
        c.card(box, label, icon, tone)
        boxes.append(box)
    return boxes


def stage_map(t: Theme) -> Canvas:  # noqa: PLR0915
    xa = 0.0
    xb = xa + PANEL_W + GAP
    xc = xb + PANEL_W + GAP
    xd = xc + PANEL_W + GAP
    d_w = PAD + CARD_W + 44 + CARD_W + PAD
    xf = xd + d_w + GAP
    xe = xf + PANEL_W + GAP
    xg = xe + PANEL_W + GAP
    width = xg + PANEL_W
    c = Canvas(
        width,
        HEIGHT,
        t,
        label=(
            "Business sources (PPT, PDF, DOCX and DOC, Excel, text, CSV, JSON and XML, HTML and Markdown) go through "
            "intake (detect type, malware scan, capture access rules) into content extraction (text and layout, "
            "equations, forms, images, charts, OCR, tables). Images, charts and OCR feed a vision model; everything "
            "feeds the unified document model, then chunking and PII redaction. Chunks feed graph building (ontology, "
            "entities and relations, entity resolution, communities and reports). Redacted chunks and the graph fill "
            "the knowledge stores (knowledge graph, vector index, provenance and versions, keyword index), which feed "
            "hybrid retrieval, answers with citations, business users, and monitoring with re-ingest."
        ),
    )
    a = _panel(c, xa, 0, 6, "Business sources")
    b = _panel(c, xb, 2, 4, "Intake")
    cx = _panel(c, xc, 0, 6, "Content extraction")
    d = _panel(c, xd, 0, 6, "Understanding", d_w)
    f = _panel(c, xf, 0, 3, "Graph building")
    e = _panel(c, xe, 2, 5, "Knowledge stores")
    g = _panel(c, xg, 2, 5, "Use and operate")

    _cards(
        c,
        a,
        0,
        [
            ("PPT", "source-ppt", "neutral"),
            ("PDF", "pdf", "neutral"),
            ("DOCX, DOC", "source-docx", "neutral"),
            ("Excel", "source-xls", "neutral"),
            ("Text", "source-text", "neutral"),
            ("CSV, JSON, XML", "source-data", "neutral"),
            ("HTML, MD", "source-html", "neutral"),
        ],
    )
    _cards(
        c,
        b,
        2,
        [
            ("Detect type", "detect-type", "neutral"),
            ("Malware scan", "malware", "warn"),
            ("Capture ACL", "capture-acl", "neutral"),
        ],
    )
    ext = _cards(
        c,
        cx,
        0,
        [
            ("Text and layout", "layout", "neutral"),
            ("Equations", "equation", "neutral"),
            ("Forms", "form", "neutral"),
            ("Images", "image", "neutral"),
            ("Charts", "chart", "neutral"),
            ("OCR", "ocr", "neutral"),
            ("Tables", "tables", "neutral"),
        ],
    )
    right_x = xd + PAD + CARD_W + 44
    (vision,) = _cards(c, d, 4, [("Vision model", "vision", "accent")], x=xd + PAD)
    unified, chunking, pii = _cards(
        c,
        d,
        4,
        [
            ("Unified doc model", "unified-model", "accent"),
            ("Chunking", "chunking", "neutral"),
            ("PII redaction", "pii", "warn"),
        ],
        x=right_x,
    )
    ontology, entities, resolution, communities = _cards(
        c,
        f,
        0,
        [
            ("Ontology", "ontology", "neutral"),
            ("Entities and relations", "entities", "neutral"),
            ("Entity resolution", "resolve", "neutral"),
            ("Communities and reports", "communities", "neutral"),
        ],
    )
    graph_store, vector, provenance, keyword = _cards(
        c,
        e,
        2,
        [
            ("Knowledge graph", "graph", "accent"),
            ("Vector index", "vector", "neutral"),
            ("Provenance and versions", "version", "neutral"),
            ("Keyword index", "indexes", "neutral"),
        ],
    )
    hybrid, answer, users, monitor = _cards(
        c,
        g,
        2,
        [
            ("Hybrid retrieval", "hybrid", "neutral"),
            ("LLM answers with citations", "cited-answer", "ok"),
            ("Business users", "roles", "neutral"),
            ("Monitoring and re-ingest", "monitor", "neutral"),
        ],
    )

    mid = HEIGHT / 2
    # panel to panel along the top of the flow
    c.arrow([(a.right, mid), (b.x, mid)])
    c.arrow([(b.right, mid), (cx.x, mid)])

    # extraction into understanding: images, charts and OCR into the vision model
    left_bus = vision.x - 14
    for box in ext[3:6]:
        if abs(box.cy - vision.cy) < 1:
            c.arrow([(box.right, box.cy), (vision.x, vision.cy)])
        else:
            c.arrow([(box.right, box.cy), (left_bus, box.cy), (left_bus, vision.cy), (vision.x, vision.cy)])
    # everything else, and the vision model, into the unified document model through one collector
    bus = unified.x - 22
    for box in (*ext[0:3], ext[6]):
        c.arrow([(box.right, box.cy), (bus, box.cy)], head=False)
    c.arrow([(bus, ext[0].cy), (bus, ext[6].cy)], head=False)
    c.arrow([(vision.right, vision.cy), (bus, vision.cy)], head=False)
    c.arrow([(bus, vision.cy), (unified.x, unified.cy)])
    # the chain inside understanding
    c.arrow([(unified.cx, unified.bottom), (chunking.cx, chunking.y)])
    c.arrow([(chunking.cx, chunking.bottom), (pii.cx, pii.y)])

    # graph building: its inputs, its internal flow
    lane = d.right + 18
    c.arrow([(unified.right, unified.cy), (lane, unified.cy), (lane, entities.cy - 12), (entities.x, entities.cy - 12)])
    c.arrow([(ontology.cx, ontology.bottom), (ontology.cx, entities.y)])
    c.arrow([(entities.cx, entities.bottom), (resolution.cx, resolution.y)])
    side = entities.x - 10
    c.arrow(
        [
            (entities.x, entities.cy + 12),
            (side, entities.cy + 12),
            (side, communities.cy),
            (communities.x, communities.cy),
        ]
    )

    # into the knowledge stores
    c.arrow([(resolution.right, resolution.cy), (graph_store.x, graph_store.cy)])
    elbow = f.right + 10
    c.arrow(
        [
            (communities.right, communities.cy),
            (elbow, communities.cy),
            (elbow, graph_store.cy + 14),
            (graph_store.x, graph_store.cy + 14),
        ]
    )
    store_bus = e.x - 10
    for store in (vector, provenance, keyword):
        c.arrow([(pii.right, pii.cy), (store_bus, pii.cy), (store_bus, store.cy), (store.x, store.cy)])

    # the stores feed hybrid retrieval, which leads on to the people who use it
    out_bus = e.right + 18
    c.arrow([(graph_store.right, graph_store.cy), (hybrid.x, hybrid.cy)])
    for store in (vector, provenance, keyword):
        c.arrow([(store.right, store.cy), (out_bus, store.cy), (out_bus, hybrid.cy), (hybrid.x, hybrid.cy)])
    c.arrow([(hybrid.cx, hybrid.bottom), (answer.cx, answer.y)])
    c.arrow([(answer.cx, answer.bottom), (users.cx, users.y)])
    c.arrow([(users.cx, users.bottom), (monitor.cx, monitor.y)])
    return c
