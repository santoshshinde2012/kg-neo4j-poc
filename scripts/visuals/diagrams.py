"""The section figures for the README and the docs. Each builder takes a palette and returns a Canvas.

Rules (same as figures.py): no title, no text on connectors, short labels next to the element, one icon per concept
(see concepts.py), everything on a 4 px grid. `FIGURES` lists every themed figure written by render_diagrams.py.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from itertools import pairwise

from kg_poc.domain.answers import AnswerStatus

from . import fonts
from .approach import approach
from .canvas import Box, Canvas
from .flow_stage import FLOW_FIGURES, STEP_FIGURES
from .journey import journey
from .one_pdf_stages import ONE_PDF_FIGURES
from .stage_map import stage_map
from .theme import CARD_H, Theme
from .walk_steps import WALK_FIGURES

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


# ---------------------------------------------------------------------- how it works (walkthrough)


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
        _hline(c, a, b)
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


STAGE_W, STAGE_GAP = 124, 18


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
        _hline(c, a, b)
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


def property_graph(t: Theme) -> Canvas:
    """The four words of a property graph, shown with one real use instruction from the sample."""
    c = Canvas(
        W,
        338,
        t,
        label=(
            "A property graph in four words, shown with the sample. A use instruction node has the label "
            "UseInstruction and properties such as accessory Wire rack, temperature 200 and unit degrees C. "
            "Relationships connect it to the food Bagel, the mode Toast, the appliance Toaster Oven 100 and the "
            "manual MAN-100 version 1. A node is a thing, a label is its kind, a relationship is a typed link and a "
            "property is a named value."
        ),
    )
    left = Box(0, 0, 620, 338)
    c.cluster(left, "Sample graph, release R0001", "graph")
    box = Box(16, 84, 240, 190)
    tn = t.tones["accent"]
    c.add(
        f'<rect x="{box.x + 0.5:g}" y="{box.y + 0.5:g}" width="{box.w - 1:g}" height="{box.h - 1:g}" rx="12" '
        f'fill="{t.card}" stroke="{tn.stroke}" stroke-width="1"/>'
    )
    c.card(Box(box.x, box.y, box.w, CARD_H), "UseInstruction", "instruction", "accent")
    mono = fonts.MONO
    rows = [("accessory", "Wire rack"), ("temperature_text", "200"), ("unit", "°C"), ("release_id", "R0001")]
    for i, (key, value) in enumerate(rows):
        y = box.y + CARD_H + 26 + i * 22
        c.text(key, box.x + 16, y, 12, t.muted, 500, mono)
        c.text(value, box.x + 16 + 128, y, 12, t.text, 500, mono)
    c.caption("More properties not shown", box.x + 16, box.y + CARD_H + 26 + 4 * 22 + 4, anchor="start")
    targets = [
        (Box(396, 56, 208, CARD_H), "Bagel", "food", "FOR_FOOD"),
        (Box(396, 126, 208, CARD_H), "Toast", "mode", "IN_MODE"),
        (Box(396, 196, 208, CARD_H), "Toaster Oven 100", "appliance", "FOR_APPLIANCE"),
        (Box(396, 266, 208, CARD_H), "MAN-100@1", "manual", "STATED_IN"),
    ]
    lane = 296
    _fan(c, box, lane, [(b, None) for b, _, _, _ in targets])
    for target, label, icon, rel in targets:
        c.card(target, label, icon)
        c.text(rel, lane + 8, target.cy - 8, 11, t.muted, 500, mono)
    right = Box(660, 0, 320, 338)
    c.cluster(right, "Four words to know")
    words = [
        ("Node: a thing", "node"),
        ("Label: its kind", "label"),
        ("Relationship: a typed link", "relationship"),
        ("Property: a named value", "property"),
    ]
    for i, (label, icon) in enumerate(words):
        c.card(Box(676, 44 + i * 74, 288, CARD_H), label, icon)
    return c


def neo4j_roles(t: Theme) -> Canvas:
    """What Neo4j does for this POC, and the features of Neo4j it does not use."""
    c = Canvas(
        W,
        248,
        t,
        label=(
            "What Neo4j does here. The application talks to one Neo4j Community database over Bolt. Neo4j stores "
            "nodes and relationships, enforces uniqueness constraints, keeps range indexes, runs full-text search "
            "over passages, holds the release registry, and switches the active release in one transaction. "
            "The document layer adds a vector index. Graph Data Science, clustering and role-based access are not used."
        ),
    )
    app = Box(0, 96, 180, CARD_H)
    c.card(app, "Python app", "core")
    c.caption("Bolt, port 17687", app.cx, app.bottom + 22)
    neo = Box(240, 0, 500, 248)
    c.cluster(neo, "Neo4j Community, one database", "database")
    jobs = [
        ("Nodes and relationships", "graph", "accent"),
        ("Uniqueness constraints", "constraints", "neutral"),
        ("Range indexes", "indexes", "neutral"),
        ("Full-text search", "full-text", "accent"),
        ("Release registry", "release", "neutral"),
        ("One-transaction switch", "atomic-switch", "accent"),
    ]
    for i, (label, icon, tone) in enumerate(jobs):
        col, row = divmod(i, 3)
        c.card(Box(neo.x + 16 + col * 244, 44 + row * 66, 228, CARD_H), label, icon, tone)
    c.arrow([(app.right, app.cy), (neo.x, app.cy)])
    unused = Box(780, 0, 200, 248)
    c.cluster(unused, "Not used here", None, dashed=True)
    for i, (label, icon) in enumerate(
        (("Graph Data Science", "algorithms"), ("Clustering", "cluster"), ("Role-based access", "permission"))
    ):
        c.card(Box(unused.x + 16, 44 + i * 66, 168, CARD_H), label, icon, dashed=True)
    return c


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
        _hline(c, a, b)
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
        _hline(c, a, b)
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
            _hline(c, a, b)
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
        _hline(c, a, b)
    back = Box(408, 168, 164, 104)
    c.vcard(back, "Go back", "restore", "warn", dashed=True, sub="Restore, old image line")
    c.arrow([(boxes[2].cx, boxes[2].bottom), (boxes[2].cx, back.y)], dashed=True, color=t.tones["warn"].fg)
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
        _hline(c, a, b)
    c.arrow([(row1[4].cx, row1[4].bottom), (row2[0].cx, row2[0].y)])
    for a, b in pairwise(row2):
        c.arrow([(a.x, a.cy), (b.right, b.cy)])
    back = t.tones["warn"].fg
    c.arrow([(row2[4].cx, row2[4].y), (row1[0].cx, row1[0].bottom)], dashed=True, color=back)
    c.caption("points back to the exact lines", row2[4].cx + 12, 214, "start")
    return c


FIGURES: dict[str, Callable[[Theme], Canvas]] = {
    "stage-map": stage_map,
    "one-pdf-journey": journey,
    "approach": approach,
    **FLOW_FIGURES,
    **STEP_FIGURES,
    **WALK_FIGURES,
    **ONE_PDF_FIGURES,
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
    "document-trace": document_trace,
    "verify-pipeline": verify_pipeline,
    "test-layers": test_layers,
    "extension-points": extension_points,
    "production-gap": production_gap,
    "config-precedence": config_precedence,
    "health-checks": health_checks,
    "container-limits": container_limits,
    "ingest-pipeline": ingest_pipeline,
    "ingest-flow": ingest_flow,
    "question-flow": question_flow,
    "property-graph": property_graph,
    "neo4j-roles": neo4j_roles,
    "release-storage": release_storage,
    "release-lifecycle": release_lifecycle,
    "cleanup-states": cleanup_states,
    "connection-retries": connection_retries,
    "backup-restore": backup_restore,
    "upgrade-path": upgrade_path,
}
