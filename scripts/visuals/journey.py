"""The journey of one PDF, end to end: thirteen stages in two rows, left to right.

Rules as everywhere: no title, no stage numbers, no text on connectors, Tabler icons, Inter labels.
"""

from __future__ import annotations

import itertools

from .canvas import Box, Canvas
from .theme import Theme

CARD_W = 112
CARD_H = 100
GAP = 28
ROW_GAP = 48
STAGES: tuple[tuple[str, str, str], ...] = (
    ("Input PDF", "pdf", "accent"),
    ("Scan", "malware", "warn"),
    ("Parse", "layout", "neutral"),
    ("Chunk", "chunking", "neutral"),
    ("Embed", "embed", "neutral"),
    ("Extract", "entities", "neutral"),
    ("Resolve", "resolve", "neutral"),
    ("Load", "database", "neutral"),
    ("Visualize", "graph", "ok"),
    ("Retrieve", "hybrid", "neutral"),
    ("Answer", "cited-answer", "neutral"),
    ("Evaluate", "check", "neutral"),
    ("Re-run", "lifecycle", "neutral"),
)
PER_ROW = 7


def journey(t: Theme) -> Canvas:
    """Draw the thirteen stages, seven on the first row and six on the second, joined by one elbow arrow."""
    width = PER_ROW * CARD_W + (PER_ROW - 1) * GAP
    height = 2 * CARD_H + ROW_GAP
    c = Canvas(
        width,
        height,
        t,
        label=(
            "The end-to-end journey of one PDF into a knowledge graph in thirteen stages: the input PDF, scan, parse, "
            "chunk, embed, extract, resolve, load into Neo4j, visualize, retrieve, answer with citations, evaluate, "
            "and re-run, update or remove."
        ),
    )
    boxes: list[Box] = []
    for i, (label, icon, tone) in enumerate(STAGES):
        row, col = divmod(i, PER_ROW)
        box = Box(col * (CARD_W + GAP), row * (CARD_H + ROW_GAP), CARD_W, CARD_H)
        c.vcard(box, label, icon, tone)
        boxes.append(box)
    for a, b in itertools.pairwise(boxes):
        if a.y == b.y:
            c.arrow([(a.right, a.cy), (b.x, b.cy)])
    last, first = boxes[PER_ROW - 1], boxes[PER_ROW]
    middle = last.bottom + ROW_GAP / 2
    c.arrow([(last.cx, last.bottom), (last.cx, middle), (first.cx, middle), (first.cx, first.y)])
    return c
