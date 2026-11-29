"""A local vision model (through Ollama) reads the chart. Its numbers are checked against the numbers OCR can see."""

from __future__ import annotations

import base64
import json
import re
import urllib.error
import urllib.request
from collections.abc import Callable, Sequence

from kg_poc.docint.charts.ports import ChartReading
from kg_poc.docint.ocr.ports import OcrLine

_PROMPT = (
    "This image may be a chart. If it is, answer with JSON only: "
    '{"is_chart": true, "title": "...", "points": [{"label": "...", "value": 0.0}]}. '
    'If it is not a chart answer {"is_chart": false}. Use only numbers printed or clearly readable in the image.'
)
Post = Callable[[str, dict[str, object]], dict[str, object]]


def _http_post(url: str, body: dict[str, object]) -> dict[str, object]:
    request = urllib.request.Request(  # noqa: S310 - the URL comes from KG_OLLAMA_URL, a local service
        url, json.dumps(body).encode(), {"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(request, timeout=180) as response:  # noqa: S310
        data = json.load(response)
    return data if isinstance(data, dict) else {}


class OllamaVisionChart:
    name = "ollama-vision"

    def __init__(self, url: str, model: str, post: Post = _http_post) -> None:
        self._url = url.rstrip("/") + "/api/generate"
        self._model = model
        self._post = post

    def interpret(self, png: bytes, lines: Sequence[OcrLine]) -> ChartReading | None:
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
