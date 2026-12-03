"""One small figure per step of the sign-in walkthrough (docs/sign-in-walkthrough.md): what goes in, what the step
does, what comes out. Same look as the document walkthrough's step figures."""

from __future__ import annotations

from collections.abc import Callable

from .canvas import Canvas
from .flow_stage import Card, StageSpec, stage_figure
from .theme import Theme

SIGN_IN_SPECS: dict[str, StageSpec] = {
    "sign-in-start": StageSpec(
        "Start Keycloak",
        (Card("Docker Compose", "container"),),
        (Card("Realm import", "files"), Card("Health check", "health")),
        (Card("Keycloak ready", "identity-provider", "accent"),),
        True,
        "Docker Compose starts Keycloak with the realm file, and the health check waits until it answers.",
    ),
    "sign-in-corpus": StageSpec(
        "Load the documents",
        (Card("Eight documents", "markdown"),),
        (Card("Ingest", "chunking"), Card("Index", "indexes"), Card("Graph", "entities")),
        (Card("Rights on each document", "capture-acl", "accent"),),
        True,
        "The eight documents are ingested, indexed and turned into a graph; each keeps the rights its source gave it.",
    ),
    "sign-in-login": StageSpec(
        "Sign in",
        (Card("auth login", "login"),),
        (
            Card("Device code", "device-login"),
            Card("Approve in Keycloak", "identity-provider"),
            Card("Check the token", "token"),
        ),
        (Card("Keychain", "secrets", "accent"),),
        True,
        "A device code is approved in the browser, the new token is checked, and the tokens go to the Keychain.",
    ),
    "sign-in-ask": StageSpec(
        "Ask as yourself",
        (Card("Question", "question"),),
        (Card("Token from Keychain", "secrets"), Card("Groups to rights", "roles"), Card("Retrieve", "full-text")),
        (Card("Cited answer", "cited-answer", "ok"),),
        True,
        "The signed-in user's groups become the rights the question is asked with, and only those documents are read.",
    ),
    "sign-in-api": StageSpec(
        "HTTP API",
        (Card("Request", "question"),),
        (Card("Bearer token", "token"), Card("Verify", "identity-provider"), Card("Rate limit", "health")),
        (Card("401 without a good token", "refused", "warn"),),
        True,
        "Every request carries a bearer token; a missing or bad token is refused with 401 before anything is read.",
    ),
    "sign-in-users": StageSpec(
        "Four users",
        (Card("Same question", "question"),),
        (Card("santosh, leo, ravi, dana", "roles"), Card("Each one's rights", "capture-acl")),
        (Card("Different answers", "cited-answer", "ok"),),
        True,
        "Four users ask the same question; each answer is built only from the documents that user may read.",
    ),
    "sign-in-removal": StageSpec(
        "Removed mid-session",
        (Card("Admin removes ravi", "roles"),),
        (
            Card("Same token", "token"),
            Card("Live group read", "identity-provider"),
            Card("Rights checked", "capture-acl"),
        ),
        (Card("Not shown any more", "not-found", "warn"),),
        True,
        "An administrator removes ravi from /risk; his next request, with the same token, no longer sees the register.",
    ),
    "sign-in-rights": StageSpec(
        "Source rights change",
        (Card("Source manifest", "files"),),
        (Card("acl-refresh", "reset"), Card("Stored rights", "database"), Card("Next question", "question")),
        (Card("leo can read it", "cited-answer", "ok"),),
        True,
        "The source gives legal access to the register; acl-refresh updates only the stored rights.",
    ),
    "sign-in-audit": StageSpec(
        "Audit trail",
        (Card("Every question", "question"),),
        (Card("Who asked", "login"), Card("As whom", "roles"), Card("Withheld ids", "logs")),
        (Card("Audit trail", "logs", "accent"),),
        False,
        "Each question records who asked, as whom, how that was proven, and the ids of what was withheld.",
    ),
    "sign-in-finish": StageSpec(
        "Clean up",
        (Card("Demo tokens", "token"),),
        (Card("Sign out", "login"), Card("Stop the API", "container"), Card("One-PDF state", "database")),
        (Card("Nothing left behind", "database", "accent"),),
        False,
        "The tokens are deleted, the API stops, and Neo4j goes back to the one-PDF state.",
    ),
}

SIGN_IN_FIGURES: dict[str, Callable[[Theme], Canvas]] = {k: stage_figure(v) for k, v in SIGN_IN_SPECS.items()}
