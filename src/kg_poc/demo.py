"""Scripted end-to-end walk-through of articles 052 to 054 on placeholder data."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from kg_poc import presenters
from kg_poc.domain.questions import ApplicationContext
from kg_poc.release.faults import StaleRateFault

if TYPE_CHECKING:
    from kg_poc.composition import App

M1_FOLIAR = ApplicationContext(market="M1", method="Foliar spray")

QUESTIONS: tuple[tuple[str, str, ApplicationContext], ...] = (
    ("graph answers 'which'", "Which products are labeled for Crop B against Pest C?", ApplicationContext()),
    (
        "a rate without context is withheld",
        "Which products are labeled for Crop B against Pest C, and at what rate?",
        ApplicationContext(),
    ),
    (
        "graph + passage joined, with citations",
        "Which products are labeled for Crop B against Pest C, and at what rate?",
        M1_FOLIAR,
    ),
    (
        "documents answer 'what does it say'",
        "What does the Product A 250 SC label say about protective equipment?",
        ApplicationContext(),
    ),
    (
        "cross-page table, footnote kept",
        "Which products are labeled for Crop G against Pest H, and at what rate?",
        ApplicationContext(market="M1"),
    ),
    ("empty graph is not a 'no'", "Which products are labeled for Crop E against Pest Z?", ApplicationContext()),
    (
        "ambiguous name is shown, not guessed",
        "Which products are labeled for Group BE crop against Pest C?",
        ApplicationContext(),
    ),
)
RATE_Q = "Which products are labeled for Crop B against Pest C, and at what rate?"


def _step(title: str) -> None:
    print(f"\n==> {title}")


def run_demo(app: App, datasets: Path) -> int:
    _step("1/7 reset the POC database and create constraints and indexes")
    app.reset()
    app.releases.ensure_schema()
    print("ok")

    _step("2/7 seed dataset v1: build a candidate, validate it, switch the active pointer")
    first = app.releases.publish(datasets / "v1")
    print(presenters.ingest_report(first.build.report))
    print(presenters.candidate(first))
    if not first.activated:
        return 1

    _step("3/7 ask the sample questions against the active release")
    for n, (label, question, ctx) in enumerate(QUESTIONS, start=1):
        print(f"\n-- Q{n}: {label}  context={ctx}")
        print(app.composer.render(app.answerer.answer(question, ctx)))

    _step("4/7 a bad candidate: v2 with a stale graph rate (P-A says 0.5, its passage says 0.6)")
    bad = app.releases.publish(datasets / "v2", [StaleRateFault("P-A", "0.5")])
    print(presenters.candidate(bad))
    active = app.registry.active()
    print(f"active release is still {active.manifest.release_id if active else None}")
    print("\n-- inspecting the failed candidate directly (never served by default):")
    print(app.composer.render(app.answerer.answer(RATE_Q, M1_FOLIAR, bad.manifest.release_id)))

    _step("5/7 a good candidate: v2 (label LBL-A version 3 changes the rate), validate, switch")
    good = app.releases.publish(datasets / "v2")
    print(presenters.candidate(good))
    print(app.composer.render(app.answerer.answer(RATE_Q, M1_FOLIAR)))

    _step("6/7 roll back to the last good release")
    target, previous = app.releases.rollback()
    print(f"active release: {target} (was {previous})")
    print(app.composer.render(app.answerer.answer(RATE_Q, M1_FOLIAR)))

    _step("7/7 release list and append-only history")
    print(presenters.releases(app.registry.list_releases()))
    print(presenters.history(app.registry.history()))
    return 0
