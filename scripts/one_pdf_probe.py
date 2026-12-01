"""Read-only looks at the live database for docs/one-pdf-journey.md: where an answer comes from.

These need Neo4j running with the one-PDF sample loaded (`./scripts/capture_one_pdf.sh` or the commands in the page).
They use the same answering code as `./run.sh docs ask`; nothing here changes the stored documents.

    uv run python scripts/one_pdf_probe.py cite QUESTION [--as-of DATE]
        the answer, and every piece of evidence it cites
    uv run python scripts/one_pdf_probe.py by-type FILE
        one question for each content type, with the page and chunk that answered it
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Callable
from pathlib import Path

from kg_poc.cli.requester import requester_from
from kg_poc.composition import App, build_app
from kg_poc.config import Settings
from kg_poc.docint.qa.model import DocAnswer, EvidenceItem


def _where(item: EvidenceItem) -> str:
    """Return `p.3 c009 box (0.1, 0.1, 0.9, 0.2)` for one piece of evidence, or the kind when it has no page."""
    if not item.doc_id:
        return item.kind
    chunk = item.chunk_id.rsplit(":", 1)[-1] if item.chunk_id else "table"
    box = f" box {tuple(round(v, 1) for v in item.box)}" if item.box else ""
    return f"p.{item.page} {chunk}{box}"


def cite(app: App, question: str, as_of: str | None = None) -> str:
    """Return the answer's rung and path and a line for each piece of evidence: id, document, page, chunk, section."""
    answer: DocAnswer = app.docint.qa.answerer.ask(
        question, as_of=as_of, requester=requester_from(argparse.Namespace())
    )
    lines = [f"question: {question}", f"rung: {answer.rung.name}   path: {answer.route.path}", f"answer: {answer.text}"]
    for item in answer.evidence:
        what = f"{item.doc_id} {_where(item)}  <{item.section}>" if item.doc_id else item.text
        lines.append(f"  [{item.id}] {item.kind:<6} {what}")
    for item in answer.related:
        lines.append(f"  related, not an answer: {item.doc_id} {_where(item)}  <{item.section}>")
    return "\n".join(lines)


def by_type(app: App, questions: list[dict[str, str]]) -> str:
    """Ask one question for each content type; return a table of how each was answered and from where."""
    rows = [("content type", "rung", "path", "cited", "question")]
    for q in questions:
        answer = app.docint.qa.answerer.ask(q["question"], requester=requester_from(argparse.Namespace()))
        cited = [_where(i).split(" box")[0] for i in answer.evidence if i.doc_id]
        shown = ", ".join(dict.fromkeys(cited)) or (
            "none; related " + ", ".join(dict.fromkeys(_where(i).split(" box")[0] for i in answer.related[:2]))
            if answer.related
            else "none"
        )
        rows.append((q["type"], answer.rung.name, answer.route.path, shown, q["question"]))
    widths = [max(len(r[i]) for r in rows) for i in range(4)]
    return "\n".join("  ".join(r[i].ljust(widths[i]) for i in range(4)) + "  " + r[4] for r in rows)


def _app() -> App:
    return build_app(Settings.from_env())


def main(argv: list[str] | None = None, make_app: Callable[[], App] = _app) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("cite")
    c.add_argument("question")
    c.add_argument("--as-of", dest="as_of")
    sub.add_parser("by-type").add_argument("file", type=Path)
    args = parser.parse_args(argv)
    with make_app() as app:
        if args.cmd == "cite":
            print(cite(app, args.question, args.as_of))
        else:
            print(by_type(app, json.loads(args.file.read_text(encoding="utf-8"))["questions"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
