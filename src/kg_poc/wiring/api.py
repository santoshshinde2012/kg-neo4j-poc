"""Wiring of the HTTP API: the application's corpus, the token verifier, the membership source and the limits."""

from __future__ import annotations

from typing import TYPE_CHECKING

from kg_poc.api.app import ApiLimits, Corpus, SearchMode, create_api
from kg_poc.docint.access import Requester
from kg_poc.docint.qa.model import DocAnswer
from kg_poc.docint.search.model import Hit
from kg_poc.wiring.auth import build_api_verifier, membership_source, principal_map

if TYPE_CHECKING:
    from fastapi import FastAPI

    from kg_poc.composition import App


def corpus_of(app: App) -> Corpus:
    """The two things the API asks of the application, each scoped to one requester."""

    def ask(question: str, as_of: str | None, who: Requester) -> DocAnswer:
        return app.docint.qa.answerer.ask(question, as_of=as_of, requester=who)

    def search(query: str, mode: SearchMode, limit: int, as_of: str | None, who: Requester) -> list[Hit]:
        scope = app.docint.access.scope(who)
        return app.docint.search.service.search(query, mode=mode, limit=limit, as_of=as_of, scope=scope)

    return Corpus(ask=ask, search=search)


def build_api(app: App) -> FastAPI:
    """The API for this application and its settings."""
    s = app.settings
    limits = ApiLimits(
        rate_per_minute=s.api_rate, timeout=s.api_timeout, max_body=s.api_max_body, concurrency=s.api_concurrency
    )
    return create_api(corpus_of(app), build_api_verifier(s), membership_source(s), principal_map(s), limits)
