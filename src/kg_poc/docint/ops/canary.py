"""Canary questions: a small set asked on a schedule against the live system. A failure means something drifted."""

from __future__ import annotations

from collections.abc import Sequence

from kg_poc.docint.ops.audit import Auditor
from kg_poc.docint.qa.evaluation import Asker, GoldQuestion, Result, run


class CanaryRunner:
    def __init__(self, asker: Asker, auditor: Auditor) -> None:
        self._asker = asker
        self._auditor = auditor

    def run(self, questions: Sequence[GoldQuestion]) -> list[Result]:
        canaries = [q for q in questions if q.canary]
        results = run(self._asker, canaries)
        failed = [r.gold.question for r in results if not r.passed]
        self._auditor.log("canary", "daily", asked=len(results), failed=len(failed), questions=failed)
        return results


def render(results: Sequence[Result]) -> str:
    lines = [f"Canary: {sum(r.passed for r in results)} of {len(results)} as expected"]
    lines += [f"  FAIL  {r.gold.question}: {'; '.join(r.problems)}" for r in results if not r.passed]
    return "\n".join(lines)
