"""Extraction results are kept, keyed by the chunk text, the extractor and its prompt version. A rebuild after a crash,
or of text that did not change, needs no new model calls."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict
from pathlib import Path

from kg_poc.docint.graph.model import ExtractedEntity, ExtractedRelation, ExtractionResult
from kg_poc.docint.graph.ports import ExtractionCache, Extractor


def cache_key(extractor_name: str, prompt_version: str, text: str, context: str) -> str:
    return hashlib.sha256("\x1f".join((extractor_name, prompt_version, context, text)).encode()).hexdigest()


def _to_json(result: ExtractionResult) -> str:
    return json.dumps(
        {"entities": [asdict(e) for e in result.entities], "relations": [asdict(r) for r in result.relations]}
    )


def _from_json(raw: str) -> ExtractionResult:
    data = json.loads(raw)
    entities = tuple(
        ExtractedEntity(e["name"], e["label"], e["confidence"], e["sentence"], tuple(tuple(p) for p in e["ids"]))
        for e in data["entities"]
    )
    return ExtractionResult(entities, tuple(ExtractedRelation(**r) for r in data["relations"]))


class MemoryExtractionCache:
    def __init__(self) -> None:
        self._items: dict[str, str] = {}

    def get(self, key: str) -> ExtractionResult | None:
        raw = self._items.get(key)
        return _from_json(raw) if raw is not None else None

    def put(self, key: str, result: ExtractionResult) -> None:
        self._items[key] = _to_json(result)


class FileExtractionCache:
    """One JSON file per key in a folder (under KG_STATE_DIR)."""

    def __init__(self, folder: Path) -> None:
        self._folder = folder

    def get(self, key: str) -> ExtractionResult | None:
        path = self._folder / f"{key}.json"
        if not path.exists():
            return None
        try:
            return _from_json(path.read_text())
        except (ValueError, KeyError, TypeError):
            return None  # a damaged entry is a miss, not a failure

    def put(self, key: str, result: ExtractionResult) -> None:
        self._folder.mkdir(parents=True, exist_ok=True)
        (self._folder / f"{key}.json").write_text(_to_json(result))


class CachedExtractor:
    """Wraps any extractor with the cache. It counts hits so a run can say how many calls it saved."""

    def __init__(self, inner: Extractor, cache: ExtractionCache) -> None:
        self._inner = inner
        self._cache = cache
        self.hits = 0
        self.misses = 0

    @property
    def name(self) -> str:
        return self._inner.name

    @property
    def prompt_version(self) -> str:
        return self._inner.prompt_version

    def extract(self, text: str, context: str) -> ExtractionResult:
        key = cache_key(self.name, self.prompt_version, text, context)
        found = self._cache.get(key)
        if found is not None:
            self.hits += 1
            return found
        self.misses += 1
        result = self._inner.extract(text, context)
        self._cache.put(key, result)
        return result
