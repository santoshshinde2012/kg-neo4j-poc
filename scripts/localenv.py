"""Settings for the helper scripts: the environment first, then the project's .env (as run.sh does), then a default.

Reading .env matters when a clone uses its own ports: without it a script would talk to whichever Neo4j owns the
default ports, and could overwrite saved results with that instance's data.
"""

from __future__ import annotations

import os
from pathlib import Path

DOTENV = Path(__file__).resolve().parent.parent / ".env"


def dotenv(name: str, path: Path | None = None) -> str | None:
    """The value of NAME in the .env file, or None when the file or the name is missing."""
    path = path or DOTENV
    if not path.is_file():
        return None
    for line in path.read_text(encoding="utf-8").splitlines():
        key, sep, value = line.strip().partition("=")
        if sep and key.strip() == name:
            return value.strip().strip("\"'")
    return None


def env(name: str, default: str) -> str:
    return os.environ.get(name) or dotenv(name) or default


def bolt_uri() -> str:
    """NEO4J_URI when set, otherwise the loopback Bolt address on this project's NEO4J_BOLT_PORT."""
    return env("NEO4J_URI", f"bolt://127.0.0.1:{env('NEO4J_BOLT_PORT', '17687')}")
