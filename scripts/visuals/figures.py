"""The README figures. Each builder takes a palette and returns a Canvas.

Rules: no title, no text on connectors, short labels inside cards, one icon set, one grid.
"""

from __future__ import annotations

from itertools import pairwise

from .canvas import Box, Canvas
from .theme import CARD_H, DARK, Theme

LOGO_BLUE = "#0969DA"
TAGLINE = "Cited answers from a graph and manual passages, released like software."
NAME = "Graph Plus Documents"


def _row(x: float, y: float, w: float, gap: float, count: int) -> list[Box]:
    return [Box(x + i * (w + gap), y, w, CARD_H) for i in range(count)]


# ---------------------------------------------------------------------- use case


def use_case(t: Theme) -> Canvas:
    w = 172
    gap = 24
    x0 = 12
    width = x0 * 2 + 5 * w + 4 * gap
    top = Box(0, 0, width, 232)
    bottom = Box(0, 264, width, 232)
    c = Canvas(
        width,
        496,
        t,
        label=(
            "A question goes to graph facts, manual text, an evidence check and a cited answer, with side exits for "
            "missing context, an ambiguous name and nothing found. A new manual becomes a candidate, passes six gates, "
            "goes live and can be rolled back."
        ),
    )
    c.cluster(top, "Ask", "message-question")
    c.cluster(bottom, "Release", "git-branch")

    ask = _row(x0, 56, w, gap, 5)
    for box, label, icon, tone in zip(
        ask,
        ["Question", "Graph facts", "Manual text", "Evidence check", "Cited answer"],
        ["help-circle", "topology-star-3", "file-text", "shield-check", "message-circle"],
        ["neutral", "neutral", "neutral", "accent", "ok"],
        strict=True,
    ):
        c.card(box, label, icon, tone)
    for a, b in pairwise(ask):
        c.arrow([(a.right, a.cy), (b.x, b.cy)])
    exits = [
        (ask[0], "Ambiguous", "tag"),
        (ask[1], "Needs context", "checklist"),
        (ask[2], "Not found", "search"),
    ]
    for src, label, icon in exits:
        box = Box(src.x, 152, w, 48)
        c.card(box, label, icon, "warn", dashed=True)
        c.arrow([(src.cx, src.bottom), (src.cx, box.y)], dashed=True, color=t.tones["warn"].fg)

    rel = _row(x0, 320, w, gap, 5)
    for box, label, icon, tone in zip(
        rel,
        ["New manual", "Candidate", "Six gates", "Live release", "Roll back"],
        ["book", "git-branch", "clipboard-check", "rocket", "arrow-back-up"],
        ["neutral", "neutral", "accent", "ok", "neutral"],
        strict=True,
    ):
        c.card(box, label, icon, tone)
    for a, b in pairwise(rel[:4]):
        c.arrow([(a.right, a.cy), (b.x, b.cy)])
    live, back = rel[3], rel[4]
    c.arrow([(back.x, back.cy + 10), (live.right, live.cy + 10)], dashed=True)
    kept = Box(rel[2].x, 416, w, 48)
    c.card(kept, "Kept out", "ban", "danger", dashed=True)
    c.arrow([(rel[2].cx, rel[2].bottom), (rel[2].cx, kept.y)], dashed=True, color=t.tones["danger"].fg)
    # the live release serves every answer
    c.arrow([(live.cx, live.y), (live.cx, ask[3].bottom)], dashed=True, color=t.tones["ok"].fg)
    return c


# ---------------------------------------------------------------------- architecture


def architecture(t: Theme) -> Canvas:
    height = 520
    ports_x, ports_w = 488, 72
    core = Box(232, 0, 352, height)
    docker = Box(632, 0, 304, 304)
    c = Canvas(
        936,
        height,
        t,
        label=(
            "run.sh and the CLI call the core: ingest, release manager, six gates and the ask service. The core "
            "depends only on ports. Adapters implement the ports: Neo4j graph, passages and registry in Docker, "
            "files on disk, and in-memory stores."
        ),
    )
    c.cluster(core, "Core", "box")
    c.cluster(docker, "Neo4j in Docker", "database", dashed=True)

    entry_w = 152
    run = Box(0, 176, entry_w, CARD_H)
    cli = Box(0, 288, entry_w, CARD_H)
    c.card(run, "run.sh", "terminal-2")
    c.card(cli, "CLI", "device-desktop")
    c.arrow([(run.cx, run.bottom), (cli.cx, cli.y)])
    c.arrow([(cli.right, cli.cy), (core.x, cli.cy)])

    services = [
        ("Ingest", "file-text", "neutral"),
        ("Release manager", "git-merge", "neutral"),
        ("Six gates", "clipboard-check", "accent"),
        ("Ask service", "message-circle", "ok"),
    ]
    node_w = 200
    nodes = []
    for i, (label, icon, tone) in enumerate(services):
        box = Box(core.x + 24, 64 + i * 112, node_w, CARD_H)
        c.card(box, label, icon, tone)
        nodes.append(box)
    band = Box(ports_x, 48, ports_w, height - 96)
    c.add(
        f'<rect x="{band.x + 0.5:g}" y="{band.y + 0.5:g}" width="{band.w - 1:g}" height="{band.h - 1:g}" '
        f'rx="14" fill="{t.card}" stroke="{t.tones["accent"].stroke}" stroke-width="1"/>',
        front=True,
    )
    c.icon("plug", band.cx - 11, band.y + 20, 22, t.tones["accent"].fg, 2)
    c.text("Ports", band.cx, band.y + 68, 12, t.muted, 600, anchor="middle")
    for box in nodes:
        c.arrow([(box.right, box.cy), (band.x, box.cy)])

    stores = [
        Box(664, 64, 240, CARD_H),
        Box(664, 144, 240, CARD_H),
        Box(664, 224, 240, CARD_H),
    ]
    for box, (label, icon) in zip(
        stores,
        [("Graph", "topology-star-3"), ("Passages", "search"), ("Release registry", "history")],
        strict=True,
    ):
        c.card(box, label, icon, "neutral")
    files = Box(664, 352, 240, CARD_H)
    memory = Box(664, 432, 240, CARD_H)
    c.card(files, "Files on disk", "folder")
    c.card(memory, "In memory", "cpu")
    c.arrow([(band.right, docker.cy), (docker.x, docker.cy)])
    c.arrow([(band.right, files.cy), (files.x, files.cy)])
    c.arrow([(band.right, memory.cy), (memory.x, memory.cy)])
    return c


# ---------------------------------------------------------------------- logo and social preview


def logo(size: int = 96) -> Canvas:
    c = Canvas(size, size, DARK, margin=0, label=NAME)
    c.add(f'<rect width="{size}" height="{size}" rx="{size * 0.25:g}" fill="{LOGO_BLUE}"/>')
    glyph = size * 0.58
    c.icon("topology-star-3", (size - glyph) / 2, (size - glyph) / 2, glyph, "#FFFFFF", 1.75)
    return c


def social_preview() -> Canvas:
    w, h = 1280, 640
    c = Canvas(w, h, DARK, margin=0, label=f"{NAME}. {TAGLINE}")
    c.add(f'<rect width="{w}" height="{h}" fill="#0D1117"/>')
    c.add(f'<rect x="1" y="1" width="{w - 2}" height="{h - 2}" fill="none" stroke="#21262D" stroke-width="2"/>')
    tile = 144
    left = 120
    top = 208
    c.add(f'<rect x="{left}" y="{top}" width="{tile}" height="{tile}" rx="36" fill="{LOGO_BLUE}"/>')
    glyph = tile * 0.58
    c.icon("topology-star-3", left + (tile - glyph) / 2, top + (tile - glyph) / 2, glyph, "#FFFFFF", 1.75)
    c.text(NAME, left + tile + 48, top + 62, 64, "#E6EDF3", 700)
    c.text("A local Neo4j proof of concept", left + tile + 48, top + 112, 28, "#9198A1", 500)
    c.text(TAGLINE, left, 444, 28, "#E6EDF3", 500)
    return c
