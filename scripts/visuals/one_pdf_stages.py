"""One figure for each stage of the one-PDF journey (docs/one-pdf-journey.md).

Rules as everywhere: no title, no text on connectors or shapes, short labels next to the element, one Tabler icon per
concept (concepts.py), Inter labels, everything on a 4 px grid. Each builder takes a palette and returns a Canvas.
"""

from __future__ import annotations

import itertools
from collections.abc import Callable, Sequence

from .canvas import Box, Canvas
from .theme import CARD_H, Theme

VW, VH = 112, 100  # a tall card: icon tile on top, label below
LANE = 28
Spec = tuple[str, str, str]  # label, concept, tone


def _row(c: Canvas, x: float, y: float, specs: Sequence[Spec], gap: float = 44, arrows: bool = True) -> list[Box]:
    """Tall cards left to right, joined by arrows."""
    boxes = [Box(x + i * (VW + gap), y, VW, VH) for i in range(len(specs))]
    for box, (label, icon, tone) in zip(boxes, specs, strict=True):
        c.vcard(box, label, icon, tone)
    if arrows:
        for a, b in itertools.pairwise(boxes):
            c.arrow([(a.right, a.cy), (b.x, b.cy)])
    return boxes


def _stack(c: Canvas, x: float, y: float, w: float, specs: Sequence[Spec], gap: float = 12) -> list[Box]:
    """Wide cards top to bottom."""
    boxes = [Box(x, y + i * (CARD_H + gap), w, CARD_H) for i in range(len(specs))]
    for box, (label, icon, tone) in zip(boxes, specs, strict=True):
        c.card(box, label, icon, tone)
    return boxes


def _fan_out(c: Canvas, src: Box, targets: Sequence[Box], lane: float | None = None) -> None:
    """One trunk from `src`, then a branch to each target."""
    lane = lane if lane is not None else src.right + LANE
    c.arrow([(src.right, src.cy), (lane, src.cy)], head=False)
    for box in targets:
        pts = (
            [(lane, src.cy), (box.x, box.cy)]
            if abs(box.cy - src.cy) < 1
            else [(lane, src.cy), (lane, box.cy), (box.x, box.cy)]
        )
        c.arrow(pts)


def _fan_in(c: Canvas, sources: Sequence[Box], dst: Box, lane: float | None = None) -> None:
    """A branch from each source to one trunk, then one arrow into `dst`."""
    lane = lane if lane is not None else dst.x - LANE
    for box in sources:
        pts = (
            [(box.right, box.cy), (lane, dst.cy)]
            if abs(box.cy - dst.cy) < 1
            else [(box.right, box.cy), (lane, box.cy), (lane, dst.cy)]
        )
        c.arrow(pts, head=False)
    c.arrow([(lane, dst.cy), (dst.x, dst.cy)])


def _pills(c: Canvas, x: float, y: float, specs: Sequence[Spec], vertical: bool = True, gap: float = 8) -> float:
    """Chips with an icon and a label; returns the width of the widest."""
    widest = 0.0
    for label, icon, tone in specs:
        w = c.pill(x, y, label, icon, tone)
        widest = max(widest, w)
        if vertical:
            y += 28 + gap
        else:
            x += w + gap
    return widest


# ------------------------------------------------------------------------------------------------- the input


def input_types(t: Theme) -> Canvas:
    """The content types on each of the four pages, colored by how far the reader gets with them."""
    colw, gap = 232, 24
    p1 = [
        ("Heading", "heading", "ok"),
        ("Paragraph", "paragraph", "ok"),
        ("List", "list", "ok"),
        ("Table", "tables", "ok"),
        ("Caption", "caption", "warn"),
        ("Footnote", "footnote", "warn"),
        ("Link", "hyperlink", "danger"),
        ("Header and footer", "furniture", "ok"),
    ]
    p2 = [
        ("Picture chart", "image", "warn"),
        ("Chart drawn as shapes", "vector-chart", "danger"),
        ("Equation", "equation", "danger"),
    ]
    p3 = [("Two columns", "columns", "warn")]
    p4 = [("Scanned page", "ocr", "ok")]
    h1 = 40 + len(p1) * 36 + 8
    h2, h3, h4 = (40 + len(p) * 36 + 8 for p in (p2, p3, p4))
    right_h = h2 + h3 + h4 + 2 * 16
    height = max(h1, right_h) + 16 + 28
    c = Canvas(
        colw * 2 + gap,
        height,
        t,
        label=(
            "The content types on the four pages of the sample PDF. Page 1 has a heading, a paragraph, a list, a "
            "table, a caption, a footnote, a link, and a header and footer. Page 2 has a picture chart, a chart drawn "
            "as shapes and an equation. Page 3 has two columns. Page 4 is a scanned page. Colors show handled, partly "
            "handled and not handled."
        ),
    )
    pages = [(0, 0, h1, "Page 1", p1), (colw + gap, 0, h2, "Page 2", p2)]
    y3 = h2 + 16
    pages += [(colw + gap, y3, h3, "Page 3", p3), (colw + gap, y3 + h3 + 16, h4, "Page 4", p4)]
    for x, y, h, label, specs in pages:
        c.cluster(Box(x, y, colw, h), label)
        _pills(c, x + 20, y + 40, specs)
    legend_y = max(h1, right_h) + 16
    lx = 0.0
    for label, icon, tone in (
        ("Handled", "pass", "ok"),
        ("Partly handled", "held", "warn"),
        ("Not handled", "fail", "danger"),
    ):
        lx += c.pill(lx, legend_y, label, icon, tone) + 12
    return c


# ------------------------------------------------------------------------------------------------- the stages


def scan(t: Theme) -> Canvas:
    """The intake checks the file passes before any reader sees it."""
    cluster = Box(160, 0, 288, 40 + 4 * CARD_H + 3 * 12 + 16)
    c = Canvas(
        cluster.right + 28 + 40 + 200,
        cluster.h,
        t,
        label=(
            "Scan. The PDF is hashed, its true type is read from the bytes, it is checked against malware signatures "
            "and its access rules are copied. A file that passes goes on to parsing; a file that fails is held for "
            "review."
        ),
    )
    pdf = Box(0, cluster.cy - VH / 2, VW, VH)
    c.vcard(pdf, "PDF file", "pdf", "accent")
    c.cluster(cluster, "Intake checks")
    _stack(
        c,
        cluster.x + 16,
        cluster.y + 40,
        cluster.w - 32,
        [
            ("Hash", "hash", "neutral"),
            ("True type", "detect-type", "neutral"),
            ("Malware signatures", "malware", "neutral"),
            ("Access rules", "capture-acl", "neutral"),
        ],
    )
    c.arrow([(pdf.right, pdf.cy), (cluster.x, pdf.cy)])
    ok = Box(cluster.right + 68, cluster.cy - 12 - CARD_H, 200, CARD_H)
    held = Box(cluster.right + 68, cluster.cy + 12, 200, CARD_H)
    c.card(ok, "Goes on to parse", "pass", "ok")
    c.card(held, "Held for review", "held", "warn")
    _fan_out(c, Box(cluster.x, cluster.y, cluster.w, cluster.h), [ok, held], lane=cluster.right + 40)
    return c


def parse(t: Theme) -> Canvas:
    """The reader turns pages into typed elements, each with a page and a box."""
    specs: list[Spec] = [
        ("Heading", "heading", "accent"),
        ("Paragraph", "paragraph", "accent"),
        ("List", "list", "accent"),
        ("Table", "tables", "accent"),
        ("Figure", "image", "accent"),
        ("Form field", "form", "accent"),
        ("Scanned text", "ocr", "accent"),
        ("Header and footer", "furniture", "neutral"),
    ]
    h = 40 + len(specs) * 36 + 8
    cluster = Box(2 * VW + 2 * 56, 0, 232, h)
    c = Canvas(
        cluster.right,
        h,
        t,
        label=(
            "Parse. The PDF pages go through the PDF reader, which returns typed elements: headings, paragraphs, "
            "lists, tables, figures, form fields, scanned text and the header and footer, each with a page and a box."
        ),
    )
    page = Box(0, h / 2 - VH / 2, VW, VH)
    reader = Box(VW + 56, h / 2 - VH / 2, VW, VH)
    c.vcard(page, "Pages", "pdf", "accent")
    c.vcard(reader, "PDF reader", "layout")
    c.arrow([(page.right, page.cy), (reader.x, reader.cy)])
    c.arrow([(reader.right, reader.cy), (cluster.x, reader.cy)])
    c.cluster(cluster, "Typed elements", "unified-model")
    _pills(c, cluster.x + 20, cluster.y + 40, specs)
    return c


def chunk(t: Theme) -> Canvas:
    """Elements become sections and chunks; each chunk carries a where-am-I line."""
    gap = 72
    width = 4 * VW + 3 * gap
    cluster = Box(0, VH + 48, width, 40 + 28 + 10 + 28 + 16)
    c = Canvas(
        width,
        cluster.bottom,
        t,
        label=(
            "Chunk. Elements are grouped under their headings as sections, and sections are cut into chunks that are "
            "written to Neo4j. Each chunk carries a where-am-I line, an overlap with the one before, summaries for "
            "tables and figures, and a link to the next chunk."
        ),
    )
    row = _row(
        c,
        0,
        0,
        [
            ("Elements", "unified-model", "neutral"),
            ("Sections", "section", "neutral"),
            ("Chunks", "chunking", "accent"),
            ("Neo4j", "database", "neutral"),
        ],
        gap=gap,
    )
    c.cluster(cluster, "What a chunk carries")
    x = cluster.x + 20
    _pills(
        c,
        x,
        cluster.y + 40,
        [
            ("Where am I line", "where-am-i", "accent"),
            ("Overlap", "overlap", "neutral"),
            ("Next link", "next-chunk", "neutral"),
        ],
        vertical=False,
    )
    _pills(
        c,
        x,
        cluster.y + 40 + 38,
        [("Table summary", "tables", "neutral"), ("Figure summary", "image", "neutral")],
        vertical=False,
    )
    c.arrow([(row[2].cx, row[2].bottom), (row[2].cx, cluster.y)], dashed=True)
    return c


def embed(t: Theme) -> Canvas:
    """Chunks get a vector and a keyword entry, stored in Neo4j."""
    cluster = Box(2 * VW + 2 * 56, 0, 2 * VW + 3 * 20, VH + 40 + 20)
    c = Canvas(
        cluster.right,
        cluster.h,
        t,
        label=(
            "Embed. Each chunk goes through the hashing embedder to get a 256-dimension vector. The vector index and "
            "the full-text index both sit on the Chunk node in Neo4j."
        ),
    )
    cy = cluster.y + 40 + VH / 2
    chunks = Box(0, cy - VH / 2, VW, VH)
    embedder = Box(VW + 56, cy - VH / 2, VW, VH)
    c.vcard(chunks, "Chunks", "chunking")
    c.vcard(embedder, "Hashing embedder", "embed", "accent")
    c.arrow([(chunks.right, chunks.cy), (embedder.x, embedder.cy)])
    c.arrow([(embedder.right, embedder.cy), (cluster.x, embedder.cy)])
    c.cluster(cluster, "Stored in Neo4j", "database")
    c.vcard(Box(cluster.x + 20, cluster.y + 40, VW, VH), "Vector index", "vector", "ok")
    c.vcard(Box(cluster.x + 20 + VW + 20, cluster.y + 40, VW, VH), "Full-text index", "full-text", "ok")
    return c


def extract(t: Theme) -> Canvas:
    """Rules read each chunk for the classes of the ontology and keep what the checker accepts."""
    gap = 56
    width = 4 * VW + 3 * gap
    top = VH + 48
    c = Canvas(
        width,
        top + VH + 24,
        t,
        label=(
            "Extract. Each chunk goes to the extractor, which uses the classes and relations of the ontology. The "
            "checker drops what the evidence does not support. What remains is stored as mentions and facts, each "
            "with its sentence and a confidence."
        ),
    )
    row = _row(
        c,
        0,
        top,
        [
            ("Chunk text", "chunking", "neutral"),
            ("Extractor", "entities", "accent"),
            ("Checker", "validate", "neutral"),
            ("Mentions and facts", "mention", "ok"),
        ],
        gap=gap,
    )
    onto = Box(row[1].x, 0, VW, VH)
    c.vcard(onto, "Ontology", "ontology")
    c.arrow([(onto.cx, onto.bottom), (onto.cx, row[1].y)])
    c.caption("rules, no model", row[1].cx, row[1].bottom + 18)
    c.caption("sentence and confidence", row[3].right, row[3].bottom + 18, anchor="end")
    return c


def resolve(t: Theme) -> Canvas:
    """Two names for one thing are merged in layers, with a link that can be undone."""
    left_w, layer_w = 172, 176
    cluster = Box(left_w + 52, 0, 2 * layer_w + 3 * 14, 40 + 3 * CARD_H + 2 * 12 + 16)
    right = Box(cluster.right + 52, 0, 188, 3 * CARD_H + 2 * 28)
    height = max(cluster.h, right.h)
    c = Canvas(
        right.right,
        height,
        t,
        label=(
            "Resolve. A mention in the text and a name in a footnote go through five layers: exact name, strong id, "
            "candidate pairs, a judge and a review queue. A match becomes a SAME_AS link to one canonical entity, "
            "which can join a community."
        ),
    )
    cluster = Box(cluster.x, height / 2 - cluster.h / 2, cluster.w, cluster.h)
    a = Box(0, height / 2 - 12 - CARD_H, left_w, CARD_H)
    b = Box(0, height / 2 + 12, left_w, CARD_H)
    c.card(a, "Orion Ltd", "mention")
    c.card(b, "Orion Limited", "footnote")
    c.cluster(cluster, "Layers", "resolve")
    inner = [(cluster.x + 14 + (i % 2) * (layer_w + 14), cluster.y + 40 + (i // 2) * (CARD_H + 12)) for i in range(5)]
    for (x, y), (label, icon) in zip(
        inner,
        [
            ("Exact name", "normalize"),
            ("Strong id", "strong-id"),
            ("Candidate pairs", "candidate"),
            ("Judge", "judge"),
            ("Review queue", "review-queue"),
        ],
        strict=True,
    ):
        c.card(Box(x, y, layer_w, CARD_H), label, icon)
    _fan_in(c, [a, b], Box(cluster.x, cluster.cy - 1, cluster.w, 2), lane=cluster.x - 26)
    top = height / 2 - right.h / 2
    link, entity, community = (Box(right.x, top + i * (CARD_H + 28), right.w, CARD_H) for i in range(3))
    c.card(link, "SAME_AS link", "same-as", "accent")
    c.card(entity, "One entity", "entities", "ok")
    c.card(community, "Community", "communities")
    c.arrow([(cluster.right, cluster.cy), (right.x - 26, cluster.cy), (right.x - 26, link.cy), (link.x, link.cy)])
    c.arrow([(link.cx, link.bottom), (entity.cx, entity.y)])
    c.arrow([(entity.cx, entity.bottom), (community.cx, community.y)])
    return c


def load(t: Theme) -> Canvas:
    """Two writes fill one Neo4j database that is guarded by constraints and indexes."""
    w = 168
    cluster = Box(w + 56, 0, 2 * w + 3 * 14, 40 + 3 * CARD_H + 2 * 12 + 16)
    out = Box(cluster.right + 56, 0, 188, CARD_H)
    c = Canvas(
        out.right,
        cluster.h,
        t,
        label=(
            "Load. Two writes, the document graph from ingest and the entity graph from the graph build, fill Neo4j. "
            "The database holds constraints, indexes, nodes, relationships and properties, and integrity rules check "
            "the result."
        ),
    )
    a = Box(0, cluster.cy - 12 - CARD_H, w, CARD_H)
    b = Box(0, cluster.cy + 12, w, CARD_H)
    c.card(a, "Document graph", "unified-model")
    c.card(b, "Entity graph", "entities")
    c.cluster(cluster, "Neo4j", "database")
    names: list[Spec] = [
        ("Constraints", "constraints", "accent"),
        ("Indexes", "indexes", "accent"),
        ("Nodes", "node", "neutral"),
        ("Relationships", "relationship", "neutral"),
        ("Properties", "property", "neutral"),
    ]
    for i, (label, icon, tone) in enumerate(names):
        x = cluster.x + 14 + (i % 2) * (w + 14)
        y = cluster.y + 40 + (i // 2) * (CARD_H + 12)
        c.card(Box(x, y, w, CARD_H), label, icon, tone)
    _fan_in(c, [a, b], Box(cluster.x, cluster.cy - 1, cluster.w, 2), lane=cluster.x - 28)
    checks = Box(out.x, cluster.cy - CARD_H / 2, out.w, CARD_H)
    c.card(checks, "Integrity rules", "integrity", "ok")
    c.arrow([(cluster.right, cluster.cy), (checks.x, checks.cy)])
    return c


def present(t: Theme) -> Canvas:
    """Neo4j Browser draws the graph in six views, each from one Cypher query."""
    w = 208
    height = 6 * CARD_H + 5 * 12
    views = Box(2 * VW + 2 * 56 + LANE, 0, w, CARD_H)
    c = Canvas(
        views.x + w,
        height,
        t,
        label=(
            "Present. Neo4j Browser reads the database and draws six views, each from one Cypher query: the document "
            "map, the entities in their chunks, the entity network, the communities, the schema and the citation "
            "path."
        ),
    )
    db = Box(0, height / 2 - VH / 2, VW, VH)
    browser = Box(VW + 56, height / 2 - VH / 2, VW, VH)
    c.vcard(db, "Neo4j", "database")
    c.vcard(browser, "Neo4j Browser", "viewer", "accent")
    c.arrow([(db.right, db.cy), (browser.x, browser.cy)])
    boxes = _stack(
        c,
        views.x,
        0,
        w,
        [
            ("Document map", "document-map", "ok"),
            ("Entities in chunks", "entities-in-chunks", "ok"),
            ("Entity network", "graph", "ok"),
            ("Communities", "communities", "ok"),
            ("Schema", "schema-view", "ok"),
            ("Citation path", "cited-answer", "ok"),
        ],
    )
    _fan_out(c, browser, boxes)
    return c


def retrieve(t: Theme) -> Canvas:
    """Three retrievers run on one question, fusion merges them and a re-ranker orders the evidence."""
    w = 176
    height = 3 * CARD_H + 2 * 16
    x1 = VW + 56 + LANE - 28
    fusion_x = x1 + 28 + w + 28 + 28
    c = Canvas(
        fusion_x + 3 * VW + 2 * 44,
        height,
        t,
        label=(
            "Retrieve. A question goes to keyword search, vector search and a walk over the entity graph. Rank fusion "
            "merges the lists, a re-ranker orders them, and the evidence comes back with its page and box."
        ),
    )
    question = Box(0, height / 2 - VH / 2, VW, VH)
    c.vcard(question, "Question", "question", "accent")
    boxes = _stack(
        c,
        x1 + 28,
        0,
        w,
        [
            ("Keyword search", "full-text", "neutral"),
            ("Vector search", "vector", "neutral"),
            ("Graph walk", "graph", "neutral"),
        ],
        gap=16,
    )
    _fan_out(c, question, boxes, lane=x1 + 8)
    fusion = Box(fusion_x, height / 2 - VH / 2, VW, VH)
    _fan_in(c, boxes, fusion, lane=fusion_x - 28)
    c.vcard(fusion, "Rank fusion", "hybrid", "accent")
    rerank = Box(fusion.right + 44, fusion.y, VW, VH)
    evidence = Box(rerank.right + 44, fusion.y, VW, VH)
    c.vcard(rerank, "Re-rank", "rerank")
    c.vcard(evidence, "Evidence", "passage", "ok")
    c.arrow([(fusion.right, fusion.cy), (rerank.x, rerank.cy)])
    c.arrow([(rerank.right, rerank.cy), (evidence.x, evidence.cy)])
    return c


def answer(t: Theme) -> Canvas:
    """A question is routed, evidence is gathered, claims are checked and the answer cites its sources."""
    gap = 28
    specs: list[Spec] = [
        ("Question", "question", "accent"),
        ("Router", "router", "neutral"),
        ("Evidence", "passage", "neutral"),
        ("Writer", "answer", "neutral"),
        ("Claim check", "support", "neutral"),
        ("Ladder", "ladder", "neutral"),
        ("Cited answer", "cited-answer", "ok"),
    ]
    width = len(specs) * VW + (len(specs) - 1) * gap
    c = Canvas(
        width,
        VH + 30,
        t,
        label=(
            "Answer. A question is routed to one of five paths, evidence is gathered, an extractive writer quotes it, "
            "a claim checker removes unsupported claims, the answer ladder picks one of four rungs, and the cited "
            "answer names the page and chunk."
        ),
    )
    row = _row(c, 0, 0, specs, gap=gap)
    c.caption("five paths", row[1].cx, VH + 18)
    c.caption("quotes only", row[3].cx, VH + 18)
    c.caption("four rungs", row[5].cx, VH + 18)
    return c


def evaluate(t: Theme) -> Canvas:
    """Five checks run on the finished graph, index and answers."""
    w = 232
    height = 5 * CARD_H + 4 * 12
    checks_x = VW + 28 + LANE - 28 + 28
    out_x = checks_x + w + 28 + 28
    c = Canvas(
        out_x + 188,
        height,
        t,
        label=(
            "Evaluate. Five checks run on the finished graph and index: integrity rules, entity precision and recall "
            "against a marked sample, search recall, the golden answer questions and answer quality. The result is a "
            "pass or a regression."
        ),
    )
    source = Box(0, height / 2 - VH / 2, VW, VH)
    c.vcard(source, "Graph and index", "database")
    boxes = _stack(
        c,
        checks_x,
        0,
        w,
        [
            ("Integrity rules", "integrity", "neutral"),
            ("Entity precision and recall", "entity-score", "neutral"),
            ("Search recall", "search-score", "neutral"),
            ("Golden questions", "gate-golden", "neutral"),
            ("Answer quality", "quality-score", "neutral"),
        ],
    )
    _fan_out(c, source, boxes, lane=checks_x - 28)
    ok = Box(out_x, height / 2 - 12 - CARD_H, 188, CARD_H)
    bad = Box(out_x, height / 2 + 12, 188, CARD_H)
    c.card(ok, "Pass", "pass", "ok")
    c.card(bad, "Below the floor", "fail", "danger")
    lane, mid = out_x - 28, height / 2
    for box in boxes:
        pts = (
            [(box.right, box.cy), (lane, mid)]
            if abs(box.cy - mid) < 1
            else [(box.right, box.cy), (lane, box.cy), (lane, mid)]
        )
        c.arrow(pts, head=False)
    for target in (ok, bad):
        c.arrow([(lane, mid), (lane, target.cy), (target.x, target.cy)])
    return c


def lifecycle(t: Theme) -> Canvas:
    """Adding, updating and removing a document, each leaving the graph and index in step."""
    w, gap, pad = 176, 32, 20
    inner = 4 * w + 3 * gap
    width = inner + 2 * pad
    a = Box(0, 0, width, 40 + CARD_H + 16)
    b = Box(0, a.bottom + 20, width, 40 + CARD_H + 16)
    c = Canvas(
        width,
        b.bottom,
        t,
        label=(
            "Re-run, update, remove. Re-ingest compares file hashes, reads only what is new or changed, rebuilds the "
            "graph and the index, and keeps old versions with valid dates. Delete removes a document and everything "
            "only it supported, and the audit trail records both."
        ),
    )
    c.cluster(a, "Add or update")
    row_a: list[Spec] = [
        ("Compare hashes", "dry-run", "neutral"),
        ("Read what changed", "ingest", "accent"),
        ("Rebuild graph and index", "lifecycle", "accent"),
        ("Versions kept", "version", "ok"),
    ]
    boxes_a = [Box(pad + i * (w + gap), a.y + 40, w, CARD_H) for i in range(4)]
    for box, (label, icon, tone) in zip(boxes_a, row_a, strict=True):
        c.card(box, label, icon, tone)
    for p, q in itertools.pairwise(boxes_a):
        c.arrow([(p.right, p.cy), (q.x, q.cy)])
    c.cluster(b, "Remove")
    row_b: list[Spec] = [
        ("Delete a document", "discarded", "danger"),
        ("Prune what only it supported", "prune", "neutral"),
        ("Audit trail", "registry", "ok"),
    ]
    boxes_b = [Box(pad + i * (w + gap), b.y + 40, w, CARD_H) for i in range(3)]
    for box, (label, icon, tone) in zip(boxes_b, row_b, strict=True):
        c.card(box, label, icon, tone)
    for p, q in itertools.pairwise(boxes_b):
        c.arrow([(p.right, p.cy), (q.x, q.cy)])
    return c


ONE_PDF_FIGURES: dict[str, Callable[[Theme], Canvas]] = {
    "one-pdf-input": input_types,
    "one-pdf-scan": scan,
    "one-pdf-parse": parse,
    "one-pdf-chunk": chunk,
    "one-pdf-embed": embed,
    "one-pdf-extract": extract,
    "one-pdf-resolve": resolve,
    "one-pdf-load": load,
    "one-pdf-present": present,
    "one-pdf-retrieve": retrieve,
    "one-pdf-answer": answer,
    "one-pdf-evaluate": evaluate,
    "one-pdf-lifecycle": lifecycle,
}
