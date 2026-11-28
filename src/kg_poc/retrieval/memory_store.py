"""In-memory and file-backed passage stores. Both satisfy PassageWriter and PassageRetriever."""

from __future__ import annotations

import json
import os
import re
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from kg_poc.domain.model import EvidenceRef, Passage
from kg_poc.ports import PassageScorer, ScoredPassage

_SAFE_ID = re.compile(r"^[A-Za-z0-9._-]+$")


def _filter(passages: Sequence[Passage], doc_version_ids: Sequence[str] | None) -> list[Passage]:
    if doc_version_ids is None:
        return list(passages)
    wanted = set(doc_version_ids)
    return [p for p in passages if p.evidence.doc_version_id in wanted]


class InMemoryPassageStore:
    def __init__(self, scorer: PassageScorer) -> None:
        self._scorer = scorer
        self._releases: dict[str, tuple[Passage, ...]] = {}

    def ensure_schema(self) -> None:
        return None

    def write(self, release_id: str, passages: Sequence[Passage]) -> None:
        self._releases[release_id] = tuple(passages)

    def delete_release(self, release_id: str) -> None:
        self._releases.pop(release_id, None)

    def reset_all(self) -> None:
        self._releases.clear()

    def has_release(self, release_id: str) -> bool:
        return release_id in self._releases

    def search(
        self, release_id: str, query: str, doc_version_ids: Sequence[str] | None, limit: int
    ) -> list[ScoredPassage]:
        candidates = _filter(self._releases.get(release_id, ()), doc_version_ids)
        return self._scorer.score(query, candidates)[:limit]


def passage_to_json(p: Passage) -> dict[str, Any]:
    e = p.evidence
    return {
        "passage_id": p.passage_id,
        "text": p.text,
        "kind": p.kind,
        "doc_version_id": e.doc_version_id,
        "sha256": e.sha256,
        "page": e.page,
        "section": e.section,
        "row": e.row,
    }


def passage_from_json(d: dict[str, Any]) -> Passage:
    row = d.get("row")
    return Passage(
        passage_id=str(d["passage_id"]),
        text=str(d["text"]),
        kind=str(d["kind"]),
        evidence=EvidenceRef(
            str(d["doc_version_id"]),
            str(d["sha256"]),
            int(d["page"]),
            str(d["section"]),
            int(row) if row is not None else None,
        ),
    )


class FilePassageStore:
    """One immutable JSON file per release, written atomically. A genuinely separate store from the graph."""

    def __init__(self, root: Path, scorer: PassageScorer) -> None:
        self._root = root
        self._scorer = scorer

    def _path(self, release_id: str) -> Path:
        if not _SAFE_ID.match(release_id):
            raise ValueError(f"unsafe release id: {release_id!r}")
        return self._root / f"{release_id}.json"

    def ensure_schema(self) -> None:
        self._root.mkdir(parents=True, exist_ok=True)

    def write(self, release_id: str, passages: Sequence[Passage]) -> None:
        self.ensure_schema()
        final = self._path(release_id)
        tmp = final.with_suffix(".tmp")
        tmp.write_text(json.dumps([passage_to_json(p) for p in passages], indent=1), encoding="utf-8")
        os.replace(tmp, final)

    def delete_release(self, release_id: str) -> None:
        self._path(release_id).unlink(missing_ok=True)

    def has_release(self, release_id: str) -> bool:
        return self._path(release_id).is_file()

    def reset_all(self) -> None:
        if self._root.is_dir():
            for path in self._root.glob("*.json"):
                path.unlink()

    def search(
        self, release_id: str, query: str, doc_version_ids: Sequence[str] | None, limit: int
    ) -> list[ScoredPassage]:
        path = self._path(release_id)
        if not path.is_file():
            return []
        passages = [passage_from_json(d) for d in json.loads(path.read_text(encoding="utf-8"))]
        return self._scorer.score(query, _filter(passages, doc_version_ids))[:limit]
