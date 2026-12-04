"""Turning an exception into one readable stderr line and an exit status, by looking it up in a table."""

from __future__ import annotations

import logging
import sys
from collections.abc import Callable
from dataclasses import dataclass

from neo4j.exceptions import AuthError, Neo4jError, ServiceUnavailable

from kg_poc.auth.model import AuthError as SignInError
from kg_poc.config import ConfigError
from kg_poc.docint.ops.spend import SpendCapError
from kg_poc.release.manager import ReleaseError

log = logging.getLogger(__name__)

SETUP = 2  # fix the setup and run again
FAILED = 1  # the work itself failed
OVER_BUDGET = 3  # the estimated cost is over KG_SPEND_CAP, so nothing was started
INTERRUPTED = 130


@dataclass(frozen=True, slots=True)
class FailureRule:
    """Exceptions of these types exit with ``status`` and print ``message(exc, uri)``."""

    types: tuple[type[BaseException], ...]
    status: int
    message: Callable[[BaseException, str], str]


def _same(exc: BaseException, _uri: str) -> str:
    """The exception's own message."""
    return str(exc)


def _auth(_exc: BaseException, _uri: str) -> str:
    """Neo4j refused the credentials."""
    return (
        "Neo4j rejected the user and password (check NEO4J_USER and NEO4J_PASSWORD; "
        "after changing the password run ./run.sh reset to recreate the demo volume; "
        "./run.sh ask and ./run.sh api sign in as NEO4J_APP_USER, which ./run.sh up creates)."
    )


def _unreachable(exc: BaseException, uri: str) -> str:
    """Neo4j could not be reached."""
    return f"cannot reach Neo4j at {uri} ({exc.__class__.__name__}). Run ./run.sh up, or use --offline."


def _neo4j(exc: BaseException, _uri: str) -> str:
    """Neo4j accepted the connection but rejected the request."""
    detail = getattr(exc, "message", None) or exc
    return f"Neo4j rejected the request ({exc.__class__.__name__}: {detail})"


def _interrupted(_exc: BaseException, _uri: str) -> str:
    """The person pressed Ctrl-C."""
    return "interrupted"


# Checked in order, so a more specific type must come before a more general one. To report a new kind of failure,
# add a rule; nothing else changes.
RULES: tuple[FailureRule, ...] = (
    FailureRule((ConfigError,), SETUP, _same),
    FailureRule((SpendCapError,), OVER_BUDGET, _same),
    FailureRule((SignInError,), SETUP, _same),
    FailureRule((AuthError,), SETUP, _auth),
    FailureRule((ServiceUnavailable, ConnectionError), SETUP, _unreachable),
    FailureRule((ReleaseError, ValueError), FAILED, _same),
    FailureRule((Neo4jError,), FAILED, _neo4j),
    FailureRule((KeyboardInterrupt,), INTERRUPTED, _interrupted),
)


def failure_status(exc: BaseException, uri: str) -> tuple[int, str]:
    """The exit status and the message for an exception."""
    for rule in RULES:
        if isinstance(exc, rule.types):
            return rule.status, rule.message(exc, uri)
    log.debug("unexpected failure", exc_info=exc)
    return FAILED, f"unexpected failure ({exc.__class__.__name__}: {exc}). Re-run with --log-level DEBUG for details."


def report_failure(exc: BaseException, uri: str) -> int:
    """Print one stderr line for the exception and return the exit status (2: fix the setup, 1: the work failed)."""
    status, message = failure_status(exc, uri)
    print(f"error: {message}", file=sys.stderr)
    return status
