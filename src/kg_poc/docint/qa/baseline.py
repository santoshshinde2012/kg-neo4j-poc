"""Is the graph worth it? The golden questions asked with the graph switched off, then on.

Practitioners often find that graph RAG answers no better than plain vector search, so the claim has to be measured on
your own questions. Each configuration answers the same golden set: vector search only, hybrid search (keyword plus
vector) only, and the full router with the graph paths. A plain-search configuration cannot take the path a question
expects, so the path is not checked here; everything else is (rung, words, cited document, cause, leaks), plus the
faithfulness of the claims.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace

from kg_poc.docint.access import Requester
from kg_poc.docint.qa import evaluation
from kg_poc.docint.qa.evaluation import Asker, GoldQuestion, Result
from kg_poc.docint.qa.faithfulness import FaithfulnessJudge


@dataclass(frozen=True, slots=True)
class Configuration:
    """One configuration's results on the golden set."""

    name: str
    results: tuple[Result, ...]

    @property
    def passed(self) -> int:
        """Questions answered as expected (the path aside)."""
        return sum(r.passed for r in self.results)

    @property
    def answered(self) -> int:
        """Questions that got an answer rather than a decline."""
        return sum(r.answer.rung.name == "ANSWER" for r in self.results)

    @property
    def faithfulness(self) -> float | None:
        """The mean judged faithfulness of the answers with claims."""
        return evaluation.faithfulness_of(list(self.results))


def compare(
    configurations: Mapping[str, Asker],
    questions: Sequence[GoldQuestion],
    requester: Requester | None = None,
    judge: FaithfulnessJudge | None = None,
) -> list[Configuration]:
    """Ask the golden set in every configuration, judging without the path."""
    pathless = [replace(q, path="") for q in questions]
    return [
        Configuration(name, tuple(evaluation.run(asker, pathless, requester, judge)))
        for name, asker in configurations.items()
    ]


def render(configurations: Sequence[Configuration]) -> str:
    """A summary line per configuration, then each question that the configurations disagree on."""
    if not configurations:
        return "No configurations to compare."
    total = len(configurations[0].results)
    width = max(len(c.name) for c in configurations)
    lines = [f"Answer baseline: {total} golden questions, path not checked", ""]
    lines.append(f"  {'configuration':<{width}}  as expected  answered  faithfulness")
    for c in configurations:
        faith = "n/a" if c.faithfulness is None else f"{c.faithfulness:.3f}"
        lines.append(f"  {c.name:<{width}}  {c.passed:>4} of {total:<3}  {c.answered:>8}  {faith:>12}")
    differing = [i for i in range(total) if len({c.results[i].passed for c in configurations}) > 1]
    if differing:
        lines += ["", "Questions where the configurations differ:"]
        for i in differing:
            lines.append(f"  {configurations[0].results[i].gold.question}")
            for c in configurations:
                r = c.results[i]
                why = "ok" if r.passed else "; ".join(r.problems)
                lines.append(f"    {c.name:<{width}}  {r.answer.rung.name:<8} {why}")
    else:
        lines += ["", "Every configuration gives the same verdict on every question."]
    return "\n".join(lines)
