"""Golden questions for answering.

Each says what a good result looks like: the rung, the path, words the answer must contain, and the document that
must be cited. Questions with no answer are in the set, because declining is a result.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from kg_poc.docint.access import Requester
from kg_poc.docint.qa.model import DocAnswer


class Asker(Protocol):
    """Port for anything that can answer a question as of a date."""

    def ask(self, question: str, *, as_of: str | None = None, requester: Requester | None = None) -> DocAnswer:
        """Answer a question as of a date, for a requester."""


@dataclass(frozen=True, slots=True)
class GoldQuestion:
    """A question with the answer, rung and sources it should give."""

    question: str
    rungs: tuple[str, ...]  # any of these counts
    path: str = ""
    contains: tuple[str, ...] = ()
    doc: str = ""
    cause: str = ""
    as_of: str | None = None
    canary: bool = False
    requester: Requester | None = None  # ask as this person instead of the one named on the command line
    excludes: tuple[str, ...] = ()  # words that must not appear anywhere in the answer, its sources included


@dataclass(frozen=True, slots=True)
class Result:
    """How the system did on one gold question."""

    gold: GoldQuestion
    answer: DocAnswer
    problems: tuple[str, ...]

    @property
    def passed(self) -> bool:
        """Return whether the answer matched the gold question."""
        return not self.problems


def _requester(who: dict[str, Any] | None) -> Requester | None:
    """The person a gold question is asked as, from {"user": ..., "groups": [...]}; None means the caller's."""
    return None if who is None else Requester.of(who.get("user", ""), who.get("groups", ()))


def load(path: Path) -> list[GoldQuestion]:
    """Load the gold questions from a file."""
    data = json.loads(path.read_text())
    return [
        GoldQuestion(
            question=q["question"],
            rungs=tuple(q["rungs"]),
            path=q.get("path", ""),
            contains=tuple(q.get("contains", ())),
            doc=q.get("doc", ""),
            cause=q.get("cause", ""),
            as_of=q.get("as_of"),
            canary=bool(q.get("canary", False)),
            requester=_requester(q.get("as")),
            excludes=tuple(q.get("excludes", ())),
        )
        for q in data["questions"]
    ]


def judge(gold: GoldQuestion, answer: DocAnswer) -> tuple[str, ...]:
    """Return the ways the answer differs from the gold question."""
    problems: list[str] = []
    if answer.rung.name not in gold.rungs:
        problems.append(f"rung {answer.rung.name}, wanted {'/'.join(gold.rungs)}")
    if gold.path and answer.route.path != gold.path:
        problems.append(f"path {answer.route.path}, wanted {gold.path}")
    body = answer.text.lower()
    problems += [f"missing '{w}'" for w in gold.contains if w.lower() not in body]
    shown = "\n".join([body, *(i.text.lower() for i in answer.evidence)])
    problems += [f"leaked '{w}'" for w in gold.excludes if w.lower() in shown]
    if gold.doc and gold.doc not in {i.doc_id for i in answer.evidence}:
        problems.append(f"{gold.doc} not cited")
    if gold.cause and (answer.cause is None or answer.cause.name != gold.cause):
        problems.append(f"cause {answer.cause.name if answer.cause else 'none'}, wanted {gold.cause}")
    return tuple(problems)


def run(asker: Asker, questions: list[GoldQuestion], requester: Requester | None = None) -> list[Result]:
    """Ask every gold question as the requester and return the results."""
    out = []
    for g in questions:
        answer = asker.ask(g.question, as_of=g.as_of, requester=g.requester or requester)
        out.append(Result(g, answer, judge(g, answer)))
    return out


def render(results: list[Result]) -> str:
    """Format the results as a table."""
    lines = ["Answer evaluation (golden questions)", ""]
    for r in results:
        mark = "ok  " if r.passed else "FAIL"
        lines.append(f"  {mark} {r.answer.rung.name:<8} {r.answer.route.path:<11} {r.gold.question}")
        lines += [f"         - {p}" for p in r.problems]
    passed = sum(r.passed for r in results)
    lines += ["", f"{passed} of {len(results)} as expected"]
    declined = [r for r in results if r.answer.rung.name == "DECLINE"]
    lines.append(f"{len(declined)} declined (the set holds questions with no answer on purpose)")
    return "\n".join(lines)
