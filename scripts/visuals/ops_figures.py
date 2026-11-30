"""Figures of running it: configuration precedence, health checks, container limits and connection retries."""

from __future__ import annotations

from itertools import pairwise

from .canvas import Box, Canvas
from .layout import fan, hline
from .theme import CARD_H, Theme


def config_precedence(t: Theme) -> Canvas:
    c = Canvas(
        852,
        248,
        t,
        label=(
            "A setting is read from the shell first, then the .env file, then the built-in default. The result is "
            "checked as a whole. If every value is valid the command runs, otherwise it exits with status 2 and lists "
            "every problem."
        ),
    )
    stack = Box(0, 0, 264, 248)
    c.cluster(stack, "Highest priority first")
    for i, (label, icon) in enumerate(
        [("Shell variable", "shell-var"), (".env file", "env-file"), ("Built-in default", "default")]
    ):
        c.card(Box(16, 44 + i * 66, 232, CARD_H), label, icon)
    merged = Box(324, 96, 232, CARD_H)
    c.card(merged, "Checked settings", "config", "accent")
    c.arrow([(stack.right, stack.cy), (merged.x, merged.cy)])
    ok = Box(620, 58, 232, CARD_H)
    bad = Box(620, 134, 232, CARD_H)
    c.card(ok, "Command runs", "pass", "ok")
    c.card(bad, "Exit 2, every problem", "fail", "danger", dashed=True)
    fan(c, merged, 588, [(ok, None), (bad, "danger")])
    return c


def health_checks(t: Theme) -> Canvas:
    height = 44 + 4 * CARD_H + 3 * 10 + 16
    c = Canvas(
        604,
        height,
        t,
        label=(
            "Health runs four checks: the Neo4j server, the database, constraints and indexes, and the active "
            "release. Exit 0 means ready, 1 means a check failed, 2 means Neo4j could not be reached."
        ),
    )
    stack = Box(0, 0, 264, height)
    c.cluster(stack, "Four checks", "health")
    checks = [
        ("Neo4j server", "container"),
        ("Database online", "database"),
        ("Constraints, indexes", "constraints"),
        ("Active release", "live"),
    ]
    for i, (label, icon) in enumerate(checks):
        c.card(Box(16, 44 + i * 66, 232, CARD_H), label, icon)
    outcomes = [
        ("Ready, exit 0", "pass", "ok", False),
        ("Check failed, exit 1", "fail", "danger", True),
        ("Unreachable, exit 2", "unreachable", "warn", True),
    ]
    top = stack.cy - (3 * CARD_H + 2 * 20) / 2
    boxes = []
    for i, (label, icon, tone, dashed) in enumerate(outcomes):
        box = Box(372, top + i * (CARD_H + 20), 232, CARD_H)
        c.card(box, label, icon, tone, dashed=dashed)
        boxes.append((box, tone if dashed else None))
    fan(c, Box(stack.x, stack.y, stack.w, stack.h), 318, boxes)
    return c


def container_limits(t: Theme) -> Canvas:
    height = 44 + 3 * CARD_H + 2 * 10 + 16
    c = Canvas(
        932,
        height,
        t,
        label=(
            "Your laptop reaches the Neo4j container only on 127.0.0.1. The container has a 1.5 GB memory limit, "
            "2 CPUs, a 512 process limit, no new privileges, a 60 second clean stop and rotated logs."
        ),
    )
    laptop = Box(0, height / 2 - 28 - 38, 176, CARD_H)
    local = Box(0, height / 2 - 28 + 38, 176, CARD_H)
    cluster = Box(456, 0, 476, height)
    c.cluster(cluster, "Neo4j container", "database")
    c.card(laptop, "Your laptop", "host")
    c.card(local, "127.0.0.1 only", "loopback", "accent")
    c.arrow([(laptop.cx, laptop.bottom), (laptop.cx, local.y)])
    c.arrow([(local.right, local.cy), (cluster.x, local.cy)])
    limits = [
        ("1.5 GB memory", "memory-limit"),
        ("2 CPUs", "cpu-limit"),
        ("512 processes", "process-limit"),
        ("No new privileges", "no-privileges"),
        ("60 s clean stop", "stop-grace"),
        ("Rotated logs", "logs"),
    ]
    for i, (label, icon) in enumerate(limits):
        col, row = i % 2, i // 2
        c.card(Box(cluster.x + 16 + col * 220, 44 + row * 66, 212, CARD_H), label, icon)
    return c


def connection_retries(t: Theme) -> Canvas:
    """How a command connects to Neo4j and what it does when something is wrong."""
    c = Canvas(
        776,
        272,
        t,
        label=(
            "How a command reaches Neo4j. The command connects. If Neo4j is still booting it retries up to three "
            "times with backoff. A wrong password stops it at once with exit status 2, and so does running out of "
            "retries. Once connected, a managed transaction runs. A transient error is retried for up to fifteen "
            "seconds. A commit finishes the command."
        ),
    )
    start, connect, tx, done = (Box(i * 204, 0, 164, 104) for i in range(4))
    c.vcard(start, "Command starts", "cli", "neutral")
    c.vcard(connect, "Connect", "database", "accent", sub="Is Neo4j answering?")
    c.vcard(tx, "Managed transaction", "atomic-switch", "accent")
    c.vcard(done, "Done", "pass", "ok", sub="Committed")
    for a, b in pairwise([start, connect, tx, done]):
        hline(c, a, b)
    stop = Box(0, 168, 164, 104)
    retry = Box(204, 168, 164, 104)
    retry_tx = Box(408, 168, 164, 104)
    c.vcard(stop, "Stop", "fail", "danger", dashed=True, sub="Exit status 2")
    c.vcard(retry, "Retry", "retry", "warn", dashed=True, sub="Up to 3 times, backoff")
    c.vcard(retry_tx, "Retry", "retry", "warn", dashed=True, sub="Up to 15 seconds")
    warn, danger = t.tones["warn"].fg, t.tones["danger"].fg
    c.arrow([(connect.cx + 14, connect.bottom), (connect.cx + 14, retry.y)], dashed=True, color=warn)
    c.arrow([(connect.cx - 14, retry.y), (connect.cx - 14, connect.bottom)], dashed=True, color=warn)
    c.arrow([(tx.cx + 14, tx.bottom), (tx.cx + 14, retry_tx.y)], dashed=True, color=warn)
    c.arrow([(tx.cx - 14, retry_tx.y), (tx.cx - 14, tx.bottom)], dashed=True, color=warn)
    c.arrow([(retry.x, retry.cy), (stop.right, stop.cy)], dashed=True, color=danger)
    c.arrow(
        [(connect.x + 24, connect.bottom), (connect.x + 24, 136), (stop.cx, 136), (stop.cx, stop.y)],
        dashed=True,
        color=danger,
    )
    return c
