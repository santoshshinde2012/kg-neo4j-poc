"""The section figures for the README and the docs. Each builder takes a palette and returns a Canvas.

Rules (same as figures.py): no title, no text on connectors, short labels next to the element, one icon per concept
(see concepts.py), everything on a 4 px grid. `FIGURES` lists every themed figure written by render_diagrams.py.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from itertools import pairwise

from kg_poc.domain.answers import AnswerStatus

from .canvas import Box, Canvas
from .theme import CARD_H, Theme

W = 980

GATES: list[tuple[str, str, bool]] = [
    ("Document coverage", "gate-coverage", True),
    ("Review queue", "gate-review", False),
    ("Graph integrity", "gate-integrity", True),
    ("Evidence alignment", "gate-alignment", True),
    ("Retrieval visibility", "gate-visibility", True),
    ("Golden questions", "gate-golden", True),
]


def _hline(c: Canvas, a: Box, b: Box, **kw: object) -> None:
    c.arrow([(a.right, a.cy), (b.x, b.cy)], **kw)  # type: ignore[arg-type]


def _fan(c: Canvas, src: Box, lane: float, targets: list[tuple[Box, str | None]]) -> None:
    """One shared trunk from `src`, then a branch to each target. A tone name makes that branch dashed and colored."""
    c.arrow([(src.right, src.cy), (lane, src.cy)], head=False)
    for box, tone in targets:
        color = c.t.tones[tone].fg if tone else None
        if abs(box.cy - src.cy) < 1:
            c.arrow([(lane, src.cy), (box.x, box.cy)], dashed=bool(tone), color=color)
        else:
            c.arrow([(lane, src.cy), (lane, box.cy), (box.x, box.cy)], dashed=bool(tone), color=color)


# ---------------------------------------------------------------------- graph model


def graph_model(t: Theme) -> Canvas:
    height = 280
    c = Canvas(
        W,
        height,
        t,
        label=(
            "Graph model. A use instruction points to its food, its mode, its appliance and the manual that states "
            "it. An appliance points to its manual and to its features."
        ),
    )
    food = Box(0, 0, 190, CARD_H)
    mode = Box(0, 224, 190, CARD_H)
    use = Box(250, 112, 240, CARD_H)
    appliance = Box(550, 0, 190, CARD_H)
    manual = Box(550, 224, 190, CARD_H)
    feature = Box(800, 0, 180, CARD_H)
    c.card(food, "Food", "food")
    c.card(mode, "Mode", "mode")
    c.card(use, "Use instruction", "instruction", "accent")
    c.card(appliance, "Appliance", "appliance")
    c.card(manual, "Manual", "manual")
    c.card(feature, "Feature", "feature")
    for target, dy in ((food, -10), (mode, 10)):
        c.arrow([(use.x, use.cy + dy), (220, use.cy + dy), (220, target.cy), (target.right, target.cy)])
    for target, dy in ((appliance, -10), (manual, 10)):
        c.arrow([(use.right, use.cy + dy), (520, use.cy + dy), (520, target.cy), (target.x, target.cy)])
    c.arrow([(appliance.cx, appliance.bottom), (appliance.cx, manual.y)])
    _hline(c, appliance, feature)
    return c


# ---------------------------------------------------------------------- answer statuses

_S = AnswerStatus
STATUS_ICONS: dict[AnswerStatus, str] = {
    _S.ANSWERED: "answer",
    _S.NEEDS_CONTEXT: "needs-context",
    _S.AMBIGUOUS_NAME: "ambiguous",
    _S.UNKNOWN_NAME: "unknown-name",
    _S.NO_EXTRACTED_ASSERTION: "not-found",
    _S.WITHHELD: "withheld",
    _S.EVIDENCE_UNAVAILABLE: "evidence-unavailable",
    _S.UNSUPPORTED_QUESTION: "unsupported",
}


def answer_statuses(t: Theme) -> Canvas:
    col_w, gap = 300, 20
    width = 3 * col_w + 2 * gap
    c = Canvas(
        width,
        248,
        t,
        label=(
            "The eight answer statuses. Answered is the only one that states a finding. Needs context, ambiguous "
            "name and unknown name ask for more. No extracted assertion, withheld and evidence unavailable say "
            "there is nothing to prove an answer. Unsupported question is out of scope."
        ),
    )

    def group(x: float, y: float, label: str, icon: str | None, tone: str, statuses: list[AnswerStatus]) -> None:
        h = 44 + len(statuses) * CARD_H + (len(statuses) - 1) * 10 + 16
        c.cluster(Box(x, y, col_w, h), label, icon)
        for i, status in enumerate(statuses):
            box = Box(x + 16, y + 44 + i * (CARD_H + 10), col_w - 32, CARD_H)
            c.card(box, status.value, STATUS_ICONS[status], tone)

    group(0, 0, "Answered", "pass", "ok", [_S.ANSWERED])
    group(0, 132, "Out of scope", "ask", "neutral", [_S.UNSUPPORTED_QUESTION])
    group(col_w + gap, 0, "Asks for more", "held", "warn", [_S.NEEDS_CONTEXT, _S.AMBIGUOUS_NAME, _S.UNKNOWN_NAME])
    group(
        2 * (col_w + gap),
        0,
        "Nothing proves an answer",
        "fail",
        "danger",
        [_S.NO_EXTRACTED_ASSERTION, _S.WITHHELD, _S.EVIDENCE_UNAVAILABLE],
    )
    return c


# ---------------------------------------------------------------------- six gates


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


# ---------------------------------------------------------------------- release story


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


# ---------------------------------------------------------------------- the question depends on context


def question_context(t: Theme) -> Canvas:
    cluster = Box(232, 0, 508, 248)
    c = Canvas(
        W,
        248,
        t,
        label=(
            "One question can have several answers, because the model, region, accessory, mode, footnote and manual "
            "version each change it. The result is one cited answer."
        ),
    )
    c.cluster(cluster, "Each of these changes the answer", "needs-context")
    items = [
        ("Appliance model", "appliance"),
        ("Region", "region"),
        ("Accessory", "accessory"),
        ("Mode", "mode"),
        ("Footnote", "footnote"),
        ("Manual version", "version"),
    ]
    for i, (label, icon) in enumerate(items):
        col, row = divmod(i, 3)
        c.card(Box(cluster.x + 16 + col * 244, 44 + row * 66, 232, CARD_H), label, icon)
    question = Box(0, cluster.cy - CARD_H / 2, 200, CARD_H)
    answer = Box(772, cluster.cy - CARD_H / 2, 208, CARD_H)
    c.card(question, "One question", "question")
    c.card(answer, "One cited answer", "answer", "ok")
    _hline(c, question, Box(cluster.x, cluster.cy - 28, 0, CARD_H))
    c.arrow([(cluster.right, cluster.cy), (answer.x, answer.cy)])
    return c


# ---------------------------------------------------------------------- graph plus documents


def graph_plus_documents(t: Theme) -> Canvas:
    c = Canvas(
        W,
        152,
        t,
        label=(
            "Which things are connected is answered by the graph. What does it say is answered by manual passages. "
            "A support check compares both before one cited answer is given."
        ),
    )
    q1, q2 = Box(0, 0, 232, CARD_H), Box(0, 96, 232, CARD_H)
    s1, s2 = Box(292, 0, 232, CARD_H), Box(292, 96, 232, CARD_H)
    check = Box(584, 48, 200, CARD_H)
    answer = Box(824, 48, 156, CARD_H)
    c.card(q1, "What is connected?", "question")
    c.card(q2, "What does it say?", "question")
    c.card(s1, "Graph facts", "graph")
    c.card(s2, "Manual text", "passage")
    c.card(check, "Support check", "support", "accent")
    c.card(answer, "Cited answer", "answer", "ok")
    _hline(c, q1, s1)
    _hline(c, q2, s2)
    lane = 554
    c.arrow([(s1.right, s1.cy), (lane, s1.cy), (lane, check.cy), (check.x, check.cy)])
    c.arrow([(s2.right, s2.cy), (lane, s2.cy), (lane, check.cy), (check.x, check.cy)])
    _hline(c, check, answer)
    return c


# ---------------------------------------------------------------------- sample data (demo dataset v1)


def sample_data(t: Theme) -> Canvas:
    col_w, gap = 232, 16
    width = 4 * col_w + 3 * gap
    c = Canvas(
        width,
        144,
        t,
        label=(
            "Four invented appliances, each chosen to show one situation. Home Oven 600: a Markdown manual with "
            "footnotes and versions. Compact Oven 450: a PDF whose table continues across pages. Air Fryer 300: "
            "three rows held for review. Steam Oven 700: a scanned image that is reported as unsupported."
        ),
    )
    items = [
        ("Home Oven 600", "Markdown", "markdown", "Footnotes and versions", "footnote", "neutral"),
        ("Compact Oven 450", "PDF", "pdf", "Table across pages", "split-table", "neutral"),
        ("Air Fryer 300", "Markdown", "markdown", "Three rows held", "held", "warn"),
        ("Steam Oven 700", "PNG scan", "image", "Reported unsupported", "unreadable", "danger"),
    ]
    for i, (name, fmt, fmt_icon, situation, s_icon, tone) in enumerate(items):
        x = i * (col_w + gap)
        c.card(Box(x, 0, col_w, CARD_H), name, "appliance")
        c.pill(x, 72, fmt, fmt_icon, "neutral")
        c.pill(x, 108, situation, s_icon, tone)
    return c


# ---------------------------------------------------------------------- extraction (walkthrough)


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


# ---------------------------------------------------------------------- walkthrough flow


def vrow(
    c: Canvas, y: float, items: list[tuple[str, str, str]], w: float, gap: float, h: float, arrows: bool
) -> list[Box]:
    boxes = [Box(i * (w + gap), y, w, h) for i in range(len(items))]
    for box, (label, icon, tone) in zip(boxes, items, strict=True):
        c.vcard(box, label, icon, tone)
    if arrows:
        for a, b in pairwise(boxes):
            _hline(c, a, b)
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


# ---------------------------------------------------------------------- verify pipeline (README)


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


# ---------------------------------------------------------------------- test layers (README)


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


# ---------------------------------------------------------------------- extension points (README)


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


# ---------------------------------------------------------------------- production gap (README)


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
        _hline(c, lb, rb)
    return c


# ---------------------------------------------------------------------- configuration precedence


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
    _fan(c, merged, 588, [(ok, None), (bad, "danger")])
    return c


# ---------------------------------------------------------------------- health checks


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
    _fan(c, Box(stack.x, stack.y, stack.w, stack.h), 318, boxes)
    return c


# ---------------------------------------------------------------------- container limits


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


# ---------------------------------------------------------------------- ingest pipeline (design notes)


def ingest_pipeline(t: Theme) -> Canvas:
    c = Canvas(
        W,
        104 + 40 + 44 + 88 + 16,
        t,
        label=(
            "Covered in this slice: discover, read pages, parse the table, merge pages, resolve names, validate, and "
            "build the graph and the passages. Not covered yet: permissions, time validity, OCR and images, and "
            "hosted models."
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
    c.cluster(cluster, "Not covered yet", None, dashed=True)
    gaps = ["Permissions", "Time validity", "OCR and images", "Hosted models"]
    icons = ["permission", "validity", "ocr", "hosted"]
    for i, (label, icon) in enumerate(zip(gaps, icons, strict=True)):
        c.vcard(Box(16 + i * 240, 188, 224, 88), label, icon, "neutral", dashed=True)
    return c


FIGURES: dict[str, Callable[[Theme], Canvas]] = {
    "graph-model": graph_model,
    "answer-statuses": answer_statuses,
    "gates": gates,
    "release-story": release_story_demo,
    "walkthrough-releases": release_story_walkthrough,
    "question-context": question_context,
    "graph-plus-documents": graph_plus_documents,
    "sample-data": sample_data,
    "extraction": extraction,
    "walkthrough-flow": walkthrough_flow,
    "verify-pipeline": verify_pipeline,
    "test-layers": test_layers,
    "extension-points": extension_points,
    "production-gap": production_gap,
    "config-precedence": config_precedence,
    "health-checks": health_checks,
    "container-limits": container_limits,
    "ingest-pipeline": ingest_pipeline,
}
