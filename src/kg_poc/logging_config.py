"""Logging setup. Messages go to stderr so stdout stays clean for answers and tables.

Levels: DEBUG (every step), INFO (lifecycle: connected, schema, release steps), WARNING (default: retries and risky
settings), ERROR. ``KG_LOG_FORMAT=json`` writes one JSON object per line for a log shipper. Secrets are never logged.
"""

from __future__ import annotations

import json
import logging
import sys
from contextvars import ContextVar
from datetime import UTC, datetime

LOGGER = "kg_poc"

# The id of the HTTP request being served, set by the API for the request's duration, so every line it logs can be
# joined to the access line and to the X-Request-ID header the caller got back.
request_id: ContextVar[str | None] = ContextVar("request_id", default=None)


class JsonFormatter(logging.Formatter):
    """Formats each log record as one JSON line."""

    def format(self, record: logging.LogRecord) -> str:
        """Format a log record as one JSON line."""
        entry = {
            "ts": datetime.fromtimestamp(record.created, UTC).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        current = request_id.get()
        if current:
            entry["request_id"] = current
        if record.exc_info:
            entry["exception"] = self.formatException(record.exc_info)
        return json.dumps(entry, ensure_ascii=False)


def configure_logging(level: str = "WARNING", fmt: str = "text") -> None:
    """Configure JSON logging; safe to call more than once.

    Idempotent: replaces the handler on the ``kg_poc``, ``neo4j`` (driver) and ``pypdf`` loggers, so repeated calls
    never duplicate output. The driver is kept at WARNING and pypdf at ERROR unless DEBUG is asked for.
    """
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(
        JsonFormatter() if fmt == "json" else logging.Formatter("%(asctime)s %(levelname)-7s %(name)s: %(message)s")
    )
    quiet = "DEBUG" if level.upper() == "DEBUG" else "WARNING"
    # pypdf warns about damaged files ("EOF marker not found"); the reader already reports the file in the review queue.
    for name, name_level in (
        (LOGGER, level.upper()),
        ("neo4j", quiet),
        ("pypdf", "DEBUG" if level.upper() == "DEBUG" else "ERROR"),
    ):
        logger = logging.getLogger(name)
        for old in list(logger.handlers):
            logger.removeHandler(old)
        logger.addHandler(handler)
        logger.setLevel(name_level)
        logger.propagate = False
