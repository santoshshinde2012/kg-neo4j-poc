"""The approach in one picture: files in, one common model, clean chunks, one Neo4j database that holds the knowledge
base and the graph, retrieval, the answer ladder; security, quality and operations run across all of it.

Rules as everywhere: no title, no stage numbers, no text on connectors, Tabler icons, Inter labels.
"""

from __future__ import annotations

from itertools import pairwise

from .canvas import Box, Canvas
from .theme import CARD_H, Theme

CARD_W = 172
GAP = 32
PAD = 20
HEADER = 44


def approach(t: Theme) -> Canvas:
    items = [
        ("Front door and readers", "detect-type", "neutral"),
        ("Typed blocks", "unified-model", "neutral"),
        ("Clean chunks", "chunking", "neutral"),
        ("Base and graph in Neo4j", "graph", "accent"),
        ("Retrieval", "hybrid", "neutral"),
        ("Answer ladder", "cited-answer", "ok"),
    ]
    width = len(items) * CARD_W + (len(items) - 1) * GAP
    top_h = 2 * PAD + CARD_H
    gap_y = 40
    band_h = HEADER + CARD_H + PAD
    c = Canvas(
        width,
        top_h + gap_y + band_h,
        t,
        label=(
            "Files go through a front door and readers into one model of typed blocks, then clean chunks, then one "
            "Neo4j database that holds the knowledge base and the graph, then retrieval and the answer ladder. "
            "Security, quality and operations run across every step."
        ),
    )
    row = [Box(i * (CARD_W + GAP), PAD, CARD_W, CARD_H) for i in range(len(items))]
    for box, (label, icon, tone) in zip(row, items, strict=True):
        c.card(box, label, icon, tone)
    for a, b in pairwise(row):
        c.arrow([(a.right, a.cy), (b.x, b.cy)])
    band = Box(0, top_h + gap_y, width, band_h)
    c.cluster(band, "Across every step")
    cross = [("Security", "pii", "warn"), ("Quality", "gate-golden", "neutral"), ("Operations", "monitor", "neutral")]
    inner = width - 2 * PAD
    w = (inner - 2 * GAP) / 3
    for i, (label, icon, tone) in enumerate(cross):
        c.card(Box(PAD + i * (w + GAP), band.y + HEADER, w, CARD_H), label, icon, tone)
    return c
