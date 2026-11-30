"""Figures of the walkthrough: extraction, the ingest and question flows, and the trace of one document."""

from __future__ import annotations

from itertools import pairwise

from .canvas import Box, Canvas
from .layout import W, hline
from .theme import CARD_H, Theme

STAGE_W, STAGE_GAP = 124, 18


def extraction(t: Theme) -> Canvas:
    height = 268
    c = Canvas(
        668,
        height,
        t,
        label=(
            "One manual becomes release content. The cooking guide table gives two use instructions for the graph, "
            "one held row, and passages. The cleaning and recipes sections become passages."
        ),
    )
    left = Box(0, 0, 264, height)
    right = Box(404, 0, 264, height)
    c.cluster(left, "Toaster Oven 100 manual", "manual")
    c.cluster(right, "Release R0001", "release")
    ys = [44, 120, 196]
    src = [
        ("Cleaning", "passage"),
        ("Cooking guide table", "table-guide"),
        ("Recipes in testing", "passage"),
    ]
    dst = [
        ("2 use instructions", "graph", "accent"),
        ("7 passages", "passage", "neutral"),
        ("1 row held", "held", "warn"),
    ]
    sb = [Box(16, y, 232, CARD_H) for y in ys]
    db = [Box(420, y, 232, CARD_H) for y in ys]
    for box, (label, icon) in zip(sb, src, strict=True):
        c.card(box, label, icon)
    for box, (label, icon, tone) in zip(db, dst, strict=True):
        c.card(box, label, icon, tone)
    x1, x2 = 292, 348
    cleaning, table, recipes = sb
    graph, passages, held = db
    c.arrow([(table.right, table.cy), (passages.x, passages.cy)])
    c.arrow([(cleaning.right, cleaning.cy), (x1, cleaning.cy), (x1, passages.cy), (passages.x, passages.cy)])
    c.arrow([(recipes.right, recipes.cy), (x1, recipes.cy), (x1, passages.cy), (passages.x, passages.cy)])
    c.arrow([(table.right, table.cy), (x2, table.cy), (x2, graph.cy), (graph.x, graph.cy)])
    c.arrow([(table.right, table.cy), (x2, table.cy), (x2, held.cy), (held.x, held.cy)])
    return c


def vrow(
    c: Canvas, y: float, items: list[tuple[str, str, str]], w: float, gap: float, h: float, arrows: bool
) -> list[Box]:
    boxes = [Box(i * (w + gap), y, w, h) for i in range(len(items))]
    for box, (label, icon, tone) in zip(boxes, items, strict=True):
        c.vcard(box, label, icon, tone)
    if arrows:
        for a, b in pairwise(boxes):
            hline(c, a, b)
    return boxes


def walkthrough_flow(t: Theme) -> Canvas:
    c = Canvas(
        W,
        104,
        t,
        label=(
            "The walkthrough in seven steps: sample files, a dry run, build with six gates, release R0001 goes live, "
            "ask a question, a new manual where R0002 fails and R0003 goes live, then roll back."
        ),
    )
    vrow(
        c,
        0,
        [
            ("Sample files", "dataset", "neutral"),
            ("Dry run", "dry-run", "neutral"),
            ("Build, six gates", "gates", "accent"),
            ("R0001 live", "live", "ok"),
            ("Ask", "question", "neutral"),
            ("R0002 fails, R0003 live", "version", "warn"),
            ("Roll back", "rollback", "neutral"),
        ],
        116,
        28,
        104,
        True,
    )
    return c


def ingest_pipeline(t: Theme) -> Canvas:
    c = Canvas(
        W,
        104 + 40 + 44 + 88 + 16,
        t,
        label=(
            "Covered in this slice: discover, read pages, parse the table, merge pages, resolve names, validate, and "
            "build the graph and the passages. Not in this first slice: permissions, time validity, OCR and images, "
            "and hosted models; the document layer adds the middle two and permissions are not built."
        ),
    )
    vrow(
        c,
        0,
        [
            ("Discover", "discover", "neutral"),
            ("Read pages", "ingest", "neutral"),
            ("Parse table", "table-guide", "neutral"),
            ("Merge pages", "consolidate", "neutral"),
            ("Resolve names", "resolve", "neutral"),
            ("Validate", "validate", "accent"),
            ("Graph and passages", "graph", "ok"),
        ],
        116,
        28,
        104,
        True,
    )
    cluster = Box(0, 144, W, 44 + 88 + 16)
    c.cluster(cluster, "Not in this first slice", None, dashed=True)
    gaps = ["Permissions", "Time validity", "OCR and images", "Hosted models"]
    icons = ["permission", "validity", "ocr", "hosted"]
    for i, (label, icon) in enumerate(zip(gaps, icons, strict=True)):
        c.vcard(Box(16 + i * 240, 188, 224, 88), label, icon, "neutral", dashed=True)
    return c


def ingest_flow(t: Theme) -> Canvas:
    """The real build: one manual, five steps, then two outputs that are stored under one release id."""
    c = Canvas(
        W,
        396,
        t,
        label=(
            "How a manual becomes a release. The catalog and vocabulary feed the name matching step. The manual file "
            "is read page by page, its tables are parsed and merged across pages, names are matched, and each row is "
            "checked. Accepted rows become use instructions. Rows that fail a check are held for review and never "
            "reach the graph. The manual text becomes passages. Use instructions and passages are stored together "
            "under one release id."
        ),
    )
    c.card(Box(578, 0, 232, CARD_H), "Catalog and vocabulary", "vocabulary")
    stages = [
        ("Manual file", "markdown", "neutral", "Markdown or PDF"),
        ("Read pages", "ingest", "neutral", "Text per page"),
        ("Parse tables", "table-guide", "neutral", "Merge across pages"),
        ("Match names", "resolve", "neutral", "Against the vocabulary"),
        ("Check rows", "validate", "accent", "Four rules"),
    ]
    boxes = [Box(i * 204, 96, 164, 104) for i in range(len(stages))]
    for box, (label, icon, tone, sub) in zip(boxes, stages, strict=True):
        c.vcard(box, label, icon, tone, sub=sub)
    for a, b in pairwise(boxes):
        hline(c, a, b)
    c.arrow([(boxes[3].cx, 56), (boxes[3].cx, boxes[3].y)])
    release = Box(386, 240, 400, 156)
    c.cluster(release, "One release id", "release")
    passages = Box(402, 284, 176, CARD_H)
    instructions = Box(594, 284, 176, CARD_H)
    held = Box(804, 284, 176, CARD_H)
    c.card(passages, "Passages", "passage")
    c.card(instructions, "Use instructions", "graph", "accent")
    c.card(held, "Held for review", "held", "warn", dashed=True)
    c.pill(402, 352, "release_id on every node", "release-tag", "accent")
    c.arrow([(540, boxes[2].bottom), (540, passages.y)])
    check_x = held.cx
    c.arrow([(check_x, boxes[4].bottom), (check_x, held.y)], dashed=True, color=t.tones["warn"].fg)
    c.arrow([(check_x, 232), (instructions.cx, 232), (instructions.cx, instructions.y)])
    return c


def question_flow(t: Theme) -> Canvas:
    """The real path of one question: seven steps, which of them ask Neo4j, and where a question stops early."""
    c = Canvas(
        W,
        320,
        t,
        label=(
            "How one question is answered. Neo4j pins the active release, matches names, looks up the graph and "
            "searches the passage text. The application reads the question, checks that the passage supports the "
            "graph fact, and writes a cited answer. A question can stop early with a status: evidence unavailable, "
            "unsupported question, unknown or ambiguous name, no extracted assertion, withheld, or needs context."
        ),
    )
    stages = [
        ("Pin release", "pointer", True, ("Evidence unavailable", "evidence-unavailable", "danger")),
        ("Read question", "question", False, ("Unsupported question", "unsupported", "neutral")),
        ("Match names", "resolve", True, ("Name unclear", "unknown-name", "warn")),
        ("Graph lookup", "graph", True, ("No extracted assertion", "not-found", "danger")),
        ("Text search", "full-text", True, None),
        ("Evidence check", "support", False, ("Withheld", "withheld", "danger")),
        ("Cited answer", "answer", False, ("Needs context", "needs-context", "warn")),
    ]
    boxes = [Box(i * (STAGE_W + STAGE_GAP), 0, STAGE_W, 112) for i in range(len(stages))]
    for i, (box, (label, icon, neo, _)) in enumerate(zip(boxes, stages, strict=True)):
        tone = "ok" if i == len(stages) - 1 else ("accent" if neo else "neutral")
        c.vcard(box, label, icon, tone, sub="Neo4j" if neo else "App code")
    for a, b in pairwise(boxes):
        hline(c, a, b)
    for box, (_, _, _, exit_) in zip(boxes, stages, strict=True):
        if exit_ is None:
            continue
        label, icon, tone = exit_
        stop = Box(box.x, 176, STAGE_W, 88)
        c.vcard(stop, label, icon, tone, dashed=True)
        c.arrow([(box.cx, box.bottom), (box.cx, stop.y)], dashed=True, color=c.t.tones[tone].fg)
    x = c.pill(0, 292, "Neo4j runs a query", "database", "accent")
    y = c.pill(x + 12, 292, "App code decides", "core", "neutral")
    c.caption("Dashed arrows leave the path with a status, not a guess", x + y + 28, 310, anchor="start")
    return c


def document_trace(t: Theme) -> Canvas:
    """One document, followed end to end. Every identifier comes from the saved runs (walkthrough_trace.py)."""
    from walkthrough_trace import load  # noqa: PLC0415  (reads the saved outputs, so only when this figure is drawn)

    d = load()
    fact = next(f for f in d.facts if f.instruction == d.answered_instruction)
    passed = sum(g.passed for g in d.gates)
    lines = " and ".join(str(n) for n in d.evidence_lines)
    c = Canvas(
        W,
        408,
        t,
        label=(
            f"One document, end to end. Build: manual {d.document}, the passage {d.cited_passage}, "
            f"{len(d.facts)} rows passed and {d.counts['held_for_review']} held, use instruction {fact.instruction}, "
            f"release {d.release_id} with {passed} of {len(d.gates)} gates passed. Ask: a question for "
            f"{d.region} and {d.accessory}, the graph hit, the passage hit, the evidence check, and a cited answer "
            f"that points back to lines {lines} of the manual."
        ),
    )
    c.cluster(Box(0, 0, W, 176), "Build once: the document becomes a release", "release")
    c.cluster(Box(0, 232, W, 176), "Ask every time: the answer points back to the document", "ask")
    w, gap, x0 = 168, 24, 22
    top = [
        ("Manual file", f"{d.document}, {len(d.manual_lines)} lines", "manual", "neutral"),
        ("Row 1 passage", d.cited_passage, "passage", "neutral"),
        ("Rows checked", f"{len(d.facts)} pass, row {d.held.row} held", "validate", "accent"),
        ("Use instruction", fact.instruction, "instruction", "accent"),
        (f"Release {d.release_id}", f"{passed} of {len(d.gates)} gates pass", "live", "ok"),
    ]
    bottom = [
        ("Question", f"{d.region}, {d.accessory}", "question", "neutral"),
        ("Graph hit", fact.instruction, "graph", "accent"),
        ("Passage hit", d.cited_passage, "passage", "neutral"),
        ("Evidence check", "supported" if d.supported else "not supported", "support", "ok"),
        ("Cited answer", f"{fact.temperature}, lines {lines}", "answer", "ok"),
    ]
    row1 = [Box(x0 + i * (w + gap), 44, w, 108) for i in range(5)]
    row2 = [Box(x0 + (4 - i) * (w + gap), 276, w, 108) for i in range(5)]
    for k, (box, (label, sub, icon, tone)) in enumerate(zip([*row1, *row2], [*top, *bottom], strict=True)):
        c.vcard(box, label, icon, tone, sub=sub)
        cx, cy = box.x + 14, box.y
        c.add(f'<circle cx="{cx:g}" cy="{cy:g}" r="10" fill="{t.tones["accent"].fg}"/>', front=True)
        c.text(str(k + 1), cx, cy + 4, 11, t.card, 700, anchor="middle")
    for a, b in pairwise(row1):
        hline(c, a, b)
    c.arrow([(row1[4].cx, row1[4].bottom), (row2[0].cx, row2[0].y)])
    for a, b in pairwise(row2):
        c.arrow([(a.x, a.cy), (b.right, b.cy)])
    back = t.tones["warn"].fg
    c.arrow([(row2[4].cx, row2[4].y), (row1[0].cx, row1[0].bottom)], dashed=True, color=back)
    c.caption("points back to the exact lines", row2[4].cx + 12, 214, "start")
    return c
