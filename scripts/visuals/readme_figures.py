"""Figures of the README: the verify pipeline, the test layers, extension points and the gap to production."""

from __future__ import annotations

from .canvas import Box, Canvas
from .layout import W, hline
from .theme import CARD_H, Theme
from .walkthrough_figures import vrow


def verify_pipeline(t: Theme) -> Canvas:
    c = Canvas(
        980,
        104,
        t,
        label=(
            "run.sh verify runs eight stages from a clean slate: check, unit, reset and up, seed, demo, health, "
            "offline demo and integration."
        ),
    )
    vrow(
        c,
        0,
        [
            ("Check", "check", "neutral"),
            ("Unit", "unit-tests", "neutral"),
            ("Reset and up", "reset", "neutral"),
            ("Seed", "seed", "neutral"),
            ("Demo", "demo", "neutral"),
            ("Health", "health", "ok"),
            ("Offline demo", "offline", "neutral"),
            ("Integration", "integration-tests", "accent"),
        ],
        104,
        21,
        104,
        True,
    )
    return c


def test_layers(t: Theme) -> Canvas:
    c = Canvas(
        524,
        314,
        t,
        label=(
            "The shared contract tests run against the in-memory and file adapters in the unit tests without Docker, "
            "and against Neo4j in the integration tests."
        ),
    )
    unit = Box(260, 0, 264, 182)
    integ = Box(260, 198, 264, 116)
    c.cluster(unit, "Unit, no Docker", "unit-tests")
    c.cluster(integ, "Integration, test container", "integration-tests")
    contracts = Box(0, 129, 200, CARD_H)
    c.card(contracts, "Shared contracts", "contracts", "accent")
    c.card(Box(276, 44, 232, CARD_H), "In memory", "memory")
    c.card(Box(276, 110, 232, CARD_H), "Files on disk", "files")
    c.card(Box(276, 242, 232, CARD_H), "Neo4j", "database")
    for target in (unit, integ):
        c.arrow([(contracts.right, contracts.cy), (230, contracts.cy), (230, target.cy), (target.x, target.cy)])
    return c


def extension_points(t: Theme) -> Canvas:
    c = Canvas(
        W,
        216,
        t,
        label=(
            "Five places to swap in your own code: a document reader for a new format, a model-backed table "
            "extractor, a validation rule, a hosted embedder for the passage store, and a release gate."
        ),
    )
    stages = [
        ("Reader", "ingest"),
        ("Table extractor", "table-guide"),
        ("Validator", "validate"),
        ("Passage store", "passage"),
        ("Release gates", "gates"),
    ]
    swaps = ["New format", "Model extractor", "New rule", "Hosted embedder", "New gate"]
    top = vrow(c, 0, [(label, icon, "accent") for label, icon in stages], 180, 20, 88, True)
    for box, label in zip(top, swaps, strict=True):
        low = Box(box.x, 128, box.w, 88)
        c.vcard(low, label, "swap", "neutral", dashed=True)
        c.arrow([(box.cx, low.y), (box.cx, box.bottom)], dashed=True)
    return c


def production_gap(t: Theme) -> Canvas:
    height = 44 + 6 * CARD_H + 5 * 10 + 16
    c = Canvas(
        980,
        height,
        t,
        label=(
            "This proof of concept compared with what a real deployment adds: a secret manager, per-service roles, "
            "TLS, metrics and alerts, off-site backups with restore drills, and a replicated cluster."
        ),
    )
    left = Box(0, 0, 440, height)
    right = Box(540, 0, 440, height)
    c.cluster(left, "In this proof of concept", "host")
    c.cluster(right, "A real deployment adds", "production")
    pairs = [
        (("Checked settings", "config"), ("Secret manager", "secrets")),
        (("One Neo4j user", "login"), ("Per-service roles", "roles")),
        (("Loopback only", "loopback"), ("TLS and network policy", "tls")),
        (("Health command", "health"), ("Metrics and alerts", "metrics")),
        (("Volume backup", "backup"), ("Off-site restore drills", "restore")),
        (("One container", "container"), ("Replicated cluster", "cluster")),
    ]
    for i, ((a, a_icon), (b, b_icon)) in enumerate(pairs):
        y = 44 + i * (CARD_H + 10)
        lb, rb = Box(16, y, 408, CARD_H), Box(556, y, 408, CARD_H)
        c.card(lb, a, a_icon)
        c.card(rb, b, b_icon, "accent")
        hline(c, lb, rb)
    return c
