"""A local vision model (through Ollama) reads the chart. Its numbers are checked against the numbers OCR can see."""

from __future__ import annotations

import base64
import json
import re
import urllib.error
from collections.abc import Sequence

from kg_poc.adapters.docint.ollama_http import Post, http_post
from kg_poc.docint.charts.ports import ChartReading
from kg_poc.docint.ocr.ports import OcrLine

_PROMPT = (
    "This image may be a chart. If it is, answer with JSON only: "
    '{"is_chart": true, "title": "...", "points": [{"label": "...", "value": 0.0}]}. '
    'If it is not a chart answer {"is_chart": false}. Use only numbers printed or clearly readable in the image.'
)


class OllamaVisionChart:
    """Reads a chart with a local vision model served by Ollama."""

    name = "ollama-vision"

    def __init__(self, url: str, model: str, post: Post = http_post) -> None:
        """Create the Ollama Vision chart."""
        self._url = url.rstrip("/") + "/api/generate"
        self._model = model
        self._post = post

    def interpret(self, png: bytes, lines: Sequence[OcrLine]) -> ChartReading | None:
        """Read the chart in the image into structured data, or return None."""
        body: dict[str, object] = {
            "model": self._model,
            "prompt": _PROMPT,
            "images": [base64.b64encode(png).decode()],
            "stream": False,
            "format": "json",
        }
        try:
            answer = self._post(self._url, body)
            parsed = json.loads(str(answer.get("response", "{}")))
        except (urllib.error.URLError, OSError, ValueError, TimeoutError):
            return None
        if not isinstance(parsed, dict) or not parsed.get("is_chart"):
            return None
        points = tuple(
            (str(p["label"]), float(p["value"]))
            for p in parsed.get("points", [])
            if isinstance(p, dict) and "label" in p and isinstance(p.get("value"), int | float)
        )
        if len(points) < 2:
            return None
        printed = {float(m.replace(",", "")) for line in lines for m in re.findall(r"\d[\d,]*\.?\d*", line.text)}
        checked = bool(printed) and all(v in printed for _, v in points)
        title = str(parsed.get("title", "")).strip()
        caption = f"Chart{f' titled {title!r}' if title else ''} read by a vision model"
        caption += "; every number matches the text printed on the picture." if checked else "; numbers not checked."
        return ChartReading(points, caption, 0.9 if checked else 0.5, self.name)
