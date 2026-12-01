"""``kgpoc serve``: run the HTTP API in front of the wired application."""

from __future__ import annotations

import argparse
from typing import Any

import uvicorn

from kg_poc.api.app import ApiLimits, Corpus, SearchMode, create_api
from kg_poc.composition import App
from kg_poc.docint.access import Requester
from kg_poc.docint.qa.model import DocAnswer
from kg_poc.docint.search.model import Hit
from kg_poc.wiring.auth import build_api_verifier, membership_source, principal_map


def add_serve_parser(sub: Any) -> None:
    """Register ``serve``."""
    serve = sub.add_parser("serve", help="run the HTTP API (bearer tokens from Keycloak; see docs/sign-in.md)")
    serve.add_argument("--host", help="listen address (default: KG_API_HOST, 127.0.0.1)")
    serve.add_argument("--port", type=int, help="listen port (default: KG_API_PORT, 18000)")


def corpus_of(app: App) -> Corpus:
    """The two things the API asks of the application, each scoped to one requester."""

    def ask(question: str, as_of: str | None, who: Requester) -> DocAnswer:
        return app.docint.qa.answerer.ask(question, as_of=as_of, requester=who)

    def search(query: str, mode: SearchMode, limit: int, as_of: str | None, who: Requester) -> list[Hit]:
        scope = app.docint.access.scope(who)
        return app.docint.search.service.search(query, mode=mode, limit=limit, as_of=as_of, scope=scope)

    return Corpus(ask=ask, search=search)


def build_api(app: App) -> Any:
    """The API for this application and its settings."""
    s = app.settings
    limits = ApiLimits(
        rate_per_minute=s.api_rate, timeout=s.api_timeout, max_body=s.api_max_body, concurrency=s.api_concurrency
    )
    return create_api(corpus_of(app), build_api_verifier(s), membership_source(s), principal_map(s), limits)


def run_serve(args: argparse.Namespace, app: App) -> int:
    """Serve until interrupted."""
    host = args.host or app.settings.api_host
    port = args.port or app.settings.api_port
    print(f"kgpoc API on http://{host}:{port} (issuer {app.settings.oidc_issuer}); Ctrl-C stops it")
    uvicorn.run(
        build_api(app),
        host=host,
        port=port,
        log_level=app.settings.log_level.lower(),
        server_header=False,
        proxy_headers=False,
        timeout_keep_alive=5,
        limit_concurrency=64,
    )
    return 0
