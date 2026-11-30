"""Figures of the release story: the six gates, the story, storage, lifecycle, backup and upgrade."""

from __future__ import annotations

from dataclasses import dataclass
from itertools import pairwise

from . import fonts
from .canvas import Box, Canvas
from .layout import W, hline
from .theme import CARD_H, Theme

GATES: list[tuple[str, str, bool]] = [
    ("Document coverage", "gate-coverage", True),
    ("Review queue", "gate-review", False),
    ("Graph integrity", "gate-integrity", True),
    ("Evidence alignment", "gate-alignment", True),
    ("Retrieval visibility", "gate-visibility", True),
    ("Golden questions", "gate-golden", True),
]


def gates(t: Theme) -> Canvas:
    cluster = Box(0, 0, W, 184)
    c = Canvas(
        W,
        280,
        t,
        label=(
            "Six release gates run in order: document coverage, review queue (reports only), graph integrity, "
            "evidence alignment, retrieval visibility and golden questions. If every blocking gate passes the "
            "release goes live, otherwise it is kept out."
        ),
    )
    c.cluster(cluster, "Six gates, in order", "gates")
    for i, (label, icon, blocking) in enumerate(GATES):
        box = Box(16 + i * 160, 44, 148, 124)
        c.vcard(
            box,
            label,
            icon,
            "accent" if blocking else "neutral",
            dashed=not blocking,
            sub=None if blocking else "Reports only",
        )
    live = Box(cluster.cx - 126 - 116, 224, 232, CARD_H)
    out = Box(cluster.cx + 126 - 116, 224, 232, CARD_H)
    c.card(live, "Live release", "live", "ok")
    c.card(out, "Kept out", "kept-out", "danger", dashed=True)
    c.arrow([(live.cx, cluster.bottom), (live.cx, live.y)])
    c.arrow([(out.cx, cluster.bottom), (out.cx, out.y)], dashed=True, color=t.tones["danger"].fg)
    return c


@dataclass(frozen=True, slots=True)
class Step:
    label: str
    release: str
    failing: frozenset[int]
    outcome: str
    outcome_icon: str
    outcome_tone: str
    chip: str


def release_story(t: Theme, steps: list[Step], label: str) -> Canvas:
    col_w, gap = 230, 20
    width = len(steps) * col_w + (len(steps) - 1) * gap
    height = 262
    c = Canvas(width, height, t, label=label)
    boxes: list[Box] = []
    for i, step in enumerate(steps):
        x = i * (col_w + gap)
        box = Box(x, 0, col_w, height)
        boxes.append(box)
        c.cluster(box, step.label)
        c.card(Box(x + 16, 44, col_w - 32, CARD_H), step.release, "release")
        for g, (_, icon, _) in enumerate(GATES):
            tone = "danger" if g in step.failing else "ok"
            c.tile(x + 16 + g * 34, 110, icon, tone)
        c.card(Box(x + 16, 150, col_w - 32, CARD_H), step.outcome, step.outcome_icon, step.outcome_tone)
        c.pill(x + 16, 218, step.chip, "pointer", "accent")
    for a, b in pairwise(boxes):
        c.arrow([(a.right, a.cy), (b.x, b.cy)])
    return c


def _story(first: str, bad: str, fixed: str, old: str, new: str) -> list[Step]:
    stale = frozenset({3, 5})
    return [
        Step("First manual", first, frozenset(), "Live", "live", "ok", f"{first} serves {old}"),
        Step("Bad build", bad, stale, "Kept out", "kept-out", "danger", f"Still {first}, {old}"),
        Step("Fixed build", fixed, frozenset(), "Live", "live", "ok", f"{fixed} serves {new}"),
        Step("Roll back", first, frozenset(), "Rolled back", "rollback", "neutral", f"{first} serves {old}"),
    ]


_STORY_LABEL = (
    "Release story in four steps. The first release passes all six gates and goes live. A bad build fails the "
    "evidence alignment and golden questions gates and is kept out. A fixed build passes and goes live with the new "
    "value. A rollback makes the first release live again."
)


def release_story_demo(t: Theme) -> Canvas:
    return release_story(t, _story("R0001", "R0002", "R0003", "200 °C", "190 °C"), _STORY_LABEL)


def release_story_walkthrough(t: Theme) -> Canvas:
    return release_story(t, _story("R0001", "R0002", "R0003", "200 °C", "180 °C"), _STORY_LABEL)


def release_storage(t: Theme) -> Canvas:
    """How releases live side by side in one database, and how one pointer decides which one readers use."""
    c = Canvas(
        W,
        398,
        t,
        label=(
            "How releases are stored. One Neo4j database holds three releases side by side. Every node and passage "
            "carries its release id. R0001 is retired, R0002 failed its gates and R0003 is active. One ActivePointer "
            "node holds the id R0003 and the previous id R0001, so readers use R0003. A release event log records "
            "every change and is only ever appended to."
        ),
    )
    releases = [
        ("R0001", "Retired", "registry", "neutral", "toaster-v1"),
        ("R0002", "Failed", "kept-out", "danger", "toaster-v2 with a stale value"),
        ("R0003", "Active", "live", "ok", "toaster-v2"),
    ]
    for i, (rid, status, icon, tone, dataset) in enumerate(releases):
        x = i * 340
        c.cluster(Box(x, 96, 300, 222), rid, "release")
        w = c.pill(x + 16, 140, status, icon, tone)
        c.caption(dataset, x + 16 + w + 10, 158, anchor="start")
        c.card(Box(x + 16, 180, 268, CARD_H), f"Nodes tagged {rid}", "graph")
        c.card(Box(x + 16, 246, 268, CARD_H), f"Passages tagged {rid}", "passage")
    pointer = Box(680, 0, 300, CARD_H)
    c.card(pointer, "ActivePointer", "pointer", "accent")
    c.text("release_id: R0003", pointer.x - 16, 22, 12, t.text, 500, fonts.MONO, anchor="end")
    c.text("previous_release_id: R0001", pointer.x - 16, 40, 12, t.muted, 500, fonts.MONO, anchor="end")
    c.arrow([(pointer.cx, pointer.bottom), (pointer.cx, 96)], color=t.tones["accent"].fg)
    log = Box(0, 342, 300, CARD_H)
    c.card(log, "Release events", "logs")
    c.caption(
        "Only ever appended to: registered, validated, failed, activated", log.right + 16, log.cy + 4, anchor="start"
    )
    return c


def release_lifecycle(t: Theme) -> Canvas:
    """The states of a release. Each card says how it gets there; a build either passes the gates or fails them."""
    c = Canvas(
        776,
        356,
        t,
        label=(
            "The life of a release. A build starts as a candidate. If the gates pass it is validated, a switch makes "
            "it active, and a later release makes it retired. A rollback makes a retired release active again. A "
            "candidate whose gate fails is marked failed. Failed and retired releases can be discarded."
        ),
    )
    stages = [
        ("Candidate", "candidate", "neutral", "Build"),
        ("Validated", "pass", "ok", "Gates pass"),
        ("Active", "live", "ok", "Switch"),
        ("Retired", "version", "neutral", "Superseded"),
    ]
    boxes = [Box(i * 204, 96, 164, 104) for i in range(len(stages))]
    for box, (label, icon, tone, sub) in zip(boxes, stages, strict=True):
        c.vcard(box, label, icon, tone, sub=sub)
    for a, b in pairwise(boxes):
        hline(c, a, b)
    c.pill(boxes[2].cx + 28, 20, "Rollback", "rollback", "accent")
    c.arrow([(boxes[3].cx, boxes[3].y), (boxes[3].cx, 72), (boxes[2].cx, 72), (boxes[2].cx, boxes[2].y)])
    failed = Box(0, 248, 164, 104)
    discarded = Box(408, 248, 164, 104)
    c.vcard(failed, "Failed", "fail", "danger", dashed=True, sub="A gate fails")
    c.vcard(discarded, "Discarded", "discarded", "warn", dashed=True, sub="Artifacts removed")
    c.arrow([(boxes[0].cx, boxes[0].bottom), (boxes[0].cx, failed.y)], dashed=True, color=t.tones["danger"].fg)
    c.arrow([(failed.right, failed.cy), (discarded.x, discarded.cy)], dashed=True, color=t.tones["warn"].fg)
    c.arrow(
        [(boxes[3].cx, boxes[3].bottom), (boxes[3].cx, discarded.cy), (discarded.right, discarded.cy)],
        dashed=True,
        color=t.tones["warn"].fg,
    )
    return c


def cleanup_states(t: Theme) -> Canvas:
    """What `up`, `down` and `reset` do to the Neo4j container and its data."""
    c = Canvas(
        776,
        176,
        t,
        label=(
            "The states of the local Neo4j. Up makes it running. Down makes it stopped, with the data kept. Reset "
            "from running or stopped deletes the data and leaves it clean. From clean, up starts it again and seed "
            "loads data. Removing the image is optional."
        ),
    )
    stopped, running, clean, image = (Box(i * 204, 0, 164, 104) for i in range(4))
    c.vcard(stopped, "Stopped", "stopped", "neutral", sub="./run.sh down")
    c.vcard(running, "Running", "container", "ok", sub="./run.sh up")
    c.vcard(clean, "Clean", "reset", "warn", sub="./run.sh reset")
    c.vcard(image, "Remove image", "discarded", "neutral", dashed=True, sub="Optional")
    for left, right in ((stopped, running), (running, clean)):
        c.arrow([(left.right, left.cy - 12), (right.x, right.cy - 12)])
        c.arrow([(right.x, right.cy + 12), (left.right, left.cy + 12)])
    c.arrow([(stopped.cx, stopped.bottom), (stopped.cx, 148), (clean.cx, 148), (clean.cx, clean.bottom)])
    c.arrow([(clean.right, clean.cy), (image.x, image.cy)], dashed=True)
    c.caption("Reset deletes the data volume", 0, 172, anchor="start")
    return c


def upgrade_path(t: Theme) -> Canvas:
    """Upgrading the Neo4j image: back up first, then go forward, and the backup is the way back."""
    c = Canvas(
        572,
        272,
        t,
        label=(
            "Upgrading the Neo4j image. Back up, read the release notes and pin the new image digest, then run up, "
            "health and verify. If there is a problem, stop Neo4j, restore the backup and put the old image line back."
        ),
    )
    steps = [
        ("Back up", "backup", "accent", "./run.sh backup"),
        ("Pin new image", "release-notes", "neutral", "Read notes, set digest"),
        ("Up and check", "health", "ok", "up, health, verify"),
    ]
    boxes = [Box(i * 204, 0, 164, 104) for i in range(len(steps))]
    for box, (label, icon, tone, sub) in zip(boxes, steps, strict=True):
        c.vcard(box, label, icon, tone, sub=sub)
    for a, b in pairwise(boxes):
        hline(c, a, b)
    back = Box(408, 168, 164, 104)
    c.vcard(back, "Go back", "restore", "warn", dashed=True, sub="Restore, old image line")
    c.arrow([(boxes[2].cx, boxes[2].bottom), (boxes[2].cx, back.y)], dashed=True, color=t.tones["warn"].fg)
    return c


def backup_restore(t: Theme) -> Canvas:
    """Backup and restore as two lanes of four steps each."""
    c = Canvas(
        816,
        376,
        t,
        label=(
            "Backup and restore. Backup runs the backup command, stops the container, archives the data volume and "
            "starts the container again. Restore runs the restore command with the yes flag, replaces the volume "
            "with the archive, starts Neo4j and applies the schema, then checks the release list and health."
        ),
    )
    lanes = [
        (
            0,
            "Backup",
            "backup",
            [
                ("Backup", "backup", "accent", "./run.sh backup"),
                ("Stop container", "stopped", "neutral", "Consistent copy"),
                ("Archive volume", "archive", "neutral", "One .tar.gz file"),
                ("Start container", "container", "ok", "Back in service"),
            ],
        ),
        (
            200,
            "Restore",
            "restore",
            [
                ("Restore", "restore", "accent", "./run.sh restore FILE --yes"),
                ("Replace volume", "swap", "warn", "With the archive"),
                ("Apply schema", "constraints", "neutral", "Start Neo4j, idempotent"),
                ("Check", "health", "ok", "release list, health"),
            ],
        ),
    ]
    for y, label, icon, cards in lanes:
        c.cluster(Box(0, y, 816, 176), label, icon)
        boxes = [Box(20 + i * 204, y + 48, 164, 108) for i in range(len(cards))]
        for box, (text, glyph, tone, sub) in zip(boxes, cards, strict=True):
            c.vcard(box, text, glyph, tone, sub=sub)
        for a, b in pairwise(boxes):
            hline(c, a, b)
    return c
