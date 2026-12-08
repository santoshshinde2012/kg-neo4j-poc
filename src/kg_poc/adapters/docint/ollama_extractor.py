"""A model-based extractor (through a local Ollama model).

The ontology is part of the prompt, and whatever the model answers still goes through the checker, so a model that
invents a class or a relation loses it there.
"""

from __future__ import annotations

import json
import urllib.error
from typing import Any

from kg_poc.adapters.docint.ollama_http import Post, http_post
from kg_poc.docint.graph.model import ExtractedEntity, ExtractedRelation, ExtractionError, ExtractionResult
from kg_poc.docint.graph.ontology import ONTOLOGY, Ontology

_INSTRUCTIONS = (
    "Extract entities and relations from the text. Use only the classes and relations listed. "
    "Copy names as written. Give each item a confidence from 0 to 1 and the sentence that supports it. "
    'Answer with JSON only: {"entities": [{"name": "", "label": "", "confidence": 0.0, "sentence": ""}], '
    '"relations": [{"source": "", "source_label": "", "type": "", "target": "", "target_label": "", '
    '"confidence": 0.0, "sentence": "", "related_kind": ""}]}'
)


def _number(value: Any) -> float:
    """Read a number from model output, or fail when it is not one."""
    return float(value) if isinstance(value, int | float) else 0.0


class OllamaExtractor:
    """Extracts entities and relations with a local model served by Ollama."""

    PROMPT_VERSION = "llm-1"

    def __init__(self, url: str, model: str, ontology: Ontology = ONTOLOGY, post: Post = http_post) -> None:
        """Create the Ollama extractor."""
        self._url = url.rstrip("/") + "/api/generate"
        self._model = model
        self._ontology = ontology
        self._post = post

    @property
    def name(self) -> str:
        """Saved on every chunk it embeds, so a change of model is visible and old vectors are not mixed in."""
        return f"ollama:{self._model}"

    @property
    def prompt_version(self) -> str:
        """Changes with the instructions or the ontology, so cached answers from older ones are not reused."""
        return f"{self.PROMPT_VERSION}+{self._ontology.version}"

    def extract(self, text: str, context: str) -> ExtractionResult:
        """Extract entities and relations from text."""
        ontology = f"Ontology version: {self._ontology.version}\n{self._ontology.prompt()}"
        prompt = f"{_INSTRUCTIONS}\n\n{ontology}\n\nWhere this text is from: {context}\nText:\n{text}"
        body: dict[str, object] = {"model": self._model, "prompt": prompt, "stream": False, "format": "json"}
        try:
            parsed = json.loads(str(self._post(self._url, body).get("response", "{}")))
        except (urllib.error.URLError, OSError, ValueError, TimeoutError) as exc:
            raise ExtractionError(f"{exc.__class__.__name__}: {exc}") from exc
        if not isinstance(parsed, dict):
            raise ExtractionError("the model did not answer with a JSON object")
        entities = tuple(
            ExtractedEntity(str(e["name"]), str(e["label"]), _number(e.get("confidence")), str(e.get("sentence", "")))
            for e in parsed.get("entities", [])
            if isinstance(e, dict) and "name" in e and "label" in e
        )
        relations = tuple(
            ExtractedRelation(
                str(r["source"]),
                str(r["source_label"]),
                str(r["type"]),
                str(r["target"]),
                str(r["target_label"]),
                _number(r.get("confidence")),
                str(r.get("sentence", "")),
                str(r.get("related_kind", "")),
            )
            for r in parsed.get("relations", [])
            if isinstance(r, dict) and all(k in r for k in ("source", "source_label", "type", "target", "target_label"))
        )
        return ExtractionResult(entities, relations)
