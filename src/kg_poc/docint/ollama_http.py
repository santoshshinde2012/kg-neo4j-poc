"""One small HTTP call to a local Ollama service, shared by the chart reader and the entity extractor."""

from __future__ import annotations

import json
import urllib.request
from collections.abc import Callable

Post = Callable[[str, dict[str, object]], dict[str, object]]


def http_post(url: str, body: dict[str, object]) -> dict[str, object]:
    """POST a JSON body and return the JSON object that comes back. Only http and https addresses are used."""
    if not url.startswith(("http://", "https://")):
        raise ValueError(f"only http and https addresses are allowed, got '{url}'")
    request = urllib.request.Request(  # noqa: S310 - the URL comes from KG_OLLAMA_URL, a local service
        url, json.dumps(body).encode(), {"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(request, timeout=180) as response:  # noqa: S310
        data = json.load(response)
    return data if isinstance(data, dict) else {}
