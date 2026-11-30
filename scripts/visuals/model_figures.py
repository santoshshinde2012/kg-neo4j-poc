"""Figures of the data model: the graph, answer statuses, context, sample data and Neo4j roles."""

from __future__ import annotations

from kg_poc.domain.answers import AnswerStatus

from . import fonts
from .canvas import Box, Canvas
from .layout import W, fan, hline
from .theme import CARD_H, Theme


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
    hline(c, appliance, feature)
    return c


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
    hline(c, question, Box(cluster.x, cluster.cy - 28, 0, CARD_H))
    c.arrow([(cluster.right, cluster.cy), (answer.x, answer.cy)])
    return c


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
    hline(c, q1, s1)
    hline(c, q2, s2)
    lane = 554
    c.arrow([(s1.right, s1.cy), (lane, s1.cy), (lane, check.cy), (check.x, check.cy)])
    c.arrow([(s2.right, s2.cy), (lane, s2.cy), (lane, check.cy), (check.x, check.cy)])
    hline(c, check, answer)
    return c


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
    fan(c, box, lane, [(b, None) for b, _, _, _ in targets])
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
