"""The journey of one PDF into a knowledge graph: ten steps in two rows, left to right.

Rules as everywhere: no title, no stage numbers, no text on connectors, Tabler icons, Inter labels.
"""

from __future__ import annotations

import itertools

from .canvas import Box, Canvas
from .theme import CARD_H, Theme

CARD_W = 148
GAP = 36
ROW_GAP = 52
STEPS: tuple[tuple[str, str, str], ...] = (
    ("One PDF", "pdf", "accent"),
    ("Scan and intake", "malware", "warn"),
    ("Parse", "layout", "neutral"),
    ("Chunk", "chunking", "neutral"),
    ("Extract", "entities", "neutral"),
    ("Resolve", "resolve", "neutral"),
    ("Load into Neo4j", "database", "neutral"),
    ("Index", "indexes", "neutral"),
    ("Ask", "ask", "neutral"),
    ("See the graph", "graph", "ok"),
)
PER_ROW = 5


def journey(t: Theme) -> Canvas:
    """Draw the ten steps, five on each row, with one arrow from the end of the first row to the start of the second."""
    width = PER_ROW * CARD_W + (PER_ROW - 1) * GAP
    height = 2 * CARD_H + ROW_GAP
    c = Canvas(
        width,
        height,
        t,
        label=(
            "The journey of one PDF into a knowledge graph. The PDF is scanned and checked at intake, parsed into "
            "typed elements, cut into chunks, searched for entities and relations, and its duplicate names are "
            "resolved. "
            "The result is loaded into Neo4j, indexed for keyword and vector search, asked questions, and shown as a "
            "graph."
        ),
    )
    boxes: list[Box] = []
    for i, (label, icon, tone) in enumerate(STEPS):
        row, col = divmod(i, PER_ROW)
        box = Box(col * (CARD_W + GAP), row * (CARD_H + ROW_GAP), CARD_W, CARD_H)
        c.card(box, label, icon, tone)
        boxes.append(box)
    for a, b in itertools.pairwise(boxes):
        if a.y == b.y:
            c.arrow([(a.right, a.cy), (b.x, b.cy)])
    last, first = boxes[PER_ROW - 1], boxes[PER_ROW]
    middle = last.bottom + ROW_GAP / 2
    c.arrow([(last.cx, last.bottom), (last.cx, middle), (first.cx, middle), (first.cx, first.y)])
    return c
