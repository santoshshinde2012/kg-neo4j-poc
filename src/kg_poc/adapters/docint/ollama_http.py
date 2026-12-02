"""One small HTTP call to a local Ollama service, shared by the chart reader and the entity extractor.

A call has a time limit and is tried again after a failure that may pass by itself: no connection, a timeout, a busy
server (HTTP 429) or a server error (HTTP 5xx). The wait doubles after each failed try. A rejected request (HTTP 4xx)
is never repeated, because sending it again cannot help. The limits come from ``KG_OLLAMA_TIMEOUT`` and
``KG_OLLAMA_RETRIES`` through :func:`configure`, which the composition root calls once at start-up.
"""

from __future__ import annotations

import json
import logging
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass

from kg_poc.telemetry import Telemetry

Post = Callable[[str, dict[str, object]], dict[str, object]]
log = logging.getLogger(__name__)

DEFAULT_TIMEOUT_S = 180.0
DEFAULT_RETRIES = 2
FIRST_WAIT_S = 1.0
BUSY = 429
SERVER_ERROR = 500


@dataclass(frozen=True, slots=True)
class CallPolicy:
    """How long one call may take, how many more tries follow a failure, and the wait before the first of them."""

    timeout: float = DEFAULT_TIMEOUT_S
    retries: int = DEFAULT_RETRIES
    first_wait: float = FIRST_WAIT_S


_policy = CallPolicy()
_sleep: Callable[[float], None] = time.sleep
_telemetry = Telemetry()
_OPERATIONS = {
    "/api/generate": "text_completion",
    "/api/chat": "chat",
    "/api/embeddings": "embeddings",
    "/api/embed": "embeddings",
}


def configure(timeout: float, retries: int, first_wait: float = FIRST_WAIT_S) -> None:
    """Set the limits every later call uses."""
    global _policy  # noqa: PLW0603 - one policy per process, set once at start-up
    _policy = CallPolicy(timeout, retries, first_wait)


def policy() -> CallPolicy:
    """The limits in force."""
    return _policy


def instrument(telemetry: Telemetry) -> None:
    """Record model calls with this telemetry (the default uses the global OpenTelemetry providers)."""
    global _telemetry  # noqa: PLW0603 - one recorder per process, like the call policy
    _telemetry = telemetry


def _operation(url: str) -> str:
    """The GenAI operation name for an Ollama endpoint."""
    return next((name for path, name in _OPERATIONS.items() if url.rstrip("/").endswith(path)), "text_completion")


def _count(value: object) -> int | None:
    """A token count from the reply, or None when it is missing."""
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _may_pass(exc: Exception) -> bool:
    """Return whether trying again could succeed: a timeout, no connection, a busy or failing server."""
    if isinstance(exc, urllib.error.HTTPError):
        return exc.code == BUSY or exc.code >= SERVER_ERROR
    return isinstance(exc, urllib.error.URLError | TimeoutError | ConnectionError)


def http_post(url: str, body: dict[str, object]) -> dict[str, object]:
    """POST a JSON body and return the JSON object that comes back. Only http and https addresses are used.

    Each call is one model-call span with the token counts Ollama reports (``prompt_eval_count``, ``eval_count``).
    """
    if not url.startswith(("http://", "https://")):
        raise ValueError(f"only http and https addresses are allowed, got '{url}'")
    with _telemetry.model_call(_operation(url), str(body.get("model", ""))) as usage:
        data = _post_with_retries(url, body)
        usage.input_tokens, usage.output_tokens = _count(data.get("prompt_eval_count")), _count(data.get("eval_count"))
        return data


def _post_with_retries(url: str, body: dict[str, object]) -> dict[str, object]:
    """POST with the call policy's time limit and retries."""
    request = urllib.request.Request(  # noqa: S310 - the URL comes from KG_OLLAMA_URL, a local service
        url, json.dumps(body).encode(), {"Content-Type": "application/json"}
    )
    wait = _policy.first_wait
    for attempt in range(_policy.retries + 1):
        try:
            with urllib.request.urlopen(request, timeout=_policy.timeout) as response:  # noqa: S310
                data = json.load(response)
            return data if isinstance(data, dict) else {}
        except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
            if attempt == _policy.retries or not _may_pass(exc):
                raise
            log.warning(
                "model service call failed (%s); try %d of %d in %.1fs", exc, attempt + 2, _policy.retries + 1, wait
            )
            _sleep(wait)
            wait *= 2
    raise AssertionError("unreachable: the last attempt returns or raises")  # pragma: no cover
