"""The FastAPI application. Built by ``create_api`` from ports, so tests run it without Keycloak or Neo4j."""

from __future__ import annotations

import asyncio
import json
import logging
import math
import re
import threading
import time
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import asdict, dataclass
from typing import Any, Literal

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict, Field

from kg_poc.api.limits import RateLimiter
from kg_poc.api.metrics import CONTENT_TYPE, ApiMetrics
from kg_poc.auth.membership import MembershipSource
from kg_poc.auth.model import AuthError, SignInRequiredError, TokenRejectedError
from kg_poc.auth.ports import TokenVerifier
from kg_poc.auth.principals import PrincipalMap
from kg_poc.auth.resolve import current_requester
from kg_poc.config import ConfigError
from kg_poc.docint.access import Requester
from kg_poc.docint.qa.model import DocAnswer
from kg_poc.docint.search.model import Hit
from kg_poc.logging_config import request_id

log = logging.getLogger(__name__)
access_log = logging.getLogger("kg_poc.api.access")

REQUEST_ID = "X-Request-ID"
_SAFE_ID = re.compile(r"[A-Za-z0-9._-]{1,64}")

MAX_QUESTION_CHARS = 2000
SearchMode = Literal["keyword", "vector", "hybrid", "rerank"]


@dataclass(frozen=True, slots=True)
class ApiLimits:
    """The service's limits."""

    rate_per_minute: int = 60  # per signed-in user
    anonymous_per_minute: int = 30  # per client address, for requests whose token fails (stops token spraying)
    timeout: float = 30.0  # seconds one question may take
    max_body: int = 16_384  # bytes
    concurrency: int = 2  # questions answered at the same time


@dataclass(frozen=True, slots=True)
class Corpus:
    """What the API needs from the application: answer a question and search, for one requester."""

    ask: Callable[[str, str | None, Requester], DocAnswer]
    search: Callable[[str, SearchMode, int, str | None, Requester], list[Hit]]


class AskBody(BaseModel):
    """A question."""

    model_config = ConfigDict(extra="forbid")
    question: str = Field(min_length=1, max_length=MAX_QUESTION_CHARS)
    as_of: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")


class SearchBody(BaseModel):
    """A search."""

    model_config = ConfigDict(extra="forbid")
    query: str = Field(min_length=1, max_length=MAX_QUESTION_CHARS)
    mode: SearchMode = "rerank"
    limit: int = Field(default=5, ge=1, le=20)
    as_of: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")


NO_TOKEN = "no token"  # noqa: S105 - a refusal reason, not a secret


def _client(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def _unauthorized(reason: str) -> HTTPException:
    """401 with the RFC 6750 header. The reason is a short phrase, never the token.

    A request with no token gets the challenge without an error code, as RFC 6750 section 3.1 asks.
    """
    challenge = 'Bearer realm="kgpoc"'
    if reason != NO_TOKEN:
        challenge += f', error="invalid_token", error_description="{reason}"'
    return HTTPException(status_code=401, detail=f"sign-in needed: {reason}", headers={"WWW-Authenticate": challenge})


class Gate:
    """Turns one request's bearer token into a requester: check the token, limit the rate, read the groups."""

    def __init__(
        self, verifier: TokenVerifier, membership: MembershipSource, principals: PrincipalMap, lim: ApiLimits
    ) -> None:
        """Create the gate."""
        self._verifier = verifier
        self._membership = membership
        self._principals = principals
        self._users = RateLimiter(lim.rate_per_minute)
        self._failures = RateLimiter(lim.anonymous_per_minute)

    def __call__(self, request: Request) -> Requester:
        """The requester of this request, or an HTTP error (401, 403, 429 or 503)."""
        scheme, _, token = request.headers.get("authorization", "").partition(" ")
        try:
            if scheme.lower() != "bearer" or not token.strip():
                raise TokenRejectedError(NO_TOKEN, "no bearer token")
            identity = self._verifier.verify(token.strip())
        except TokenRejectedError as exc:
            wait = self._failures.allow(_client(request))
            if wait:
                raise HTTPException(429, "too many failed sign-ins", {"Retry-After": str(math.ceil(wait))}) from exc
            log.info("refused a token from %s: %s", _client(request), exc.reason)
            raise _unauthorized(exc.reason) from exc
        except AuthError as exc:  # the key set could not be read: refuse, never fall back
            log.warning("token check unavailable: %s", exc)
            raise HTTPException(503, "sign-in cannot be checked right now") from exc
        wait = self._users.allow(identity.subject)
        if wait:
            raise HTTPException(429, "too many requests", {"Retry-After": str(math.ceil(wait))})
        try:
            return current_requester(identity, self._membership, self._principals)
        except SignInRequiredError as exc:
            raise HTTPException(403, str(exc)) from exc
        except AuthError as exc:
            log.warning("membership unavailable: %s", exc)
            raise HTTPException(503, "group membership cannot be checked right now") from exc


class Bounded:
    """Runs blocking work in a thread, at most ``concurrency`` at a time, and gives up after ``timeout`` seconds."""

    def __init__(self, lim: ApiLimits) -> None:
        """Create the runner."""
        self._slots = threading.BoundedSemaphore(lim.concurrency)
        self._timeout = lim.timeout

    async def __call__(self, work: Callable[[], Any]) -> Any:
        """Run the work, or raise 504."""

        def run() -> Any:
            if not self._slots.acquire(timeout=self._timeout):
                raise TimeoutError
            try:
                return work()
            finally:
                self._slots.release()

        try:
            return await asyncio.wait_for(run_in_threadpool(run), timeout=self._timeout)
        except TimeoutError as exc:
            raise HTTPException(504, f"no answer within {self._timeout:g} seconds") from exc


def _add_error_handlers(api: FastAPI) -> None:
    """Map setup problems to 503 with what to run, so a request never sees a bare 500 for them."""

    @api.exception_handler(ConfigError)
    async def not_ready(_request: Request, exc: ConfigError) -> JSONResponse:
        log.warning("setup problem: %s", exc)  # for example an index built with another model
        return JSONResponse({"detail": f"the service is not ready: {exc}"}, status_code=503)


def request_id_of(request: Request) -> str:
    """The caller's X-Request-ID when it is short and plain (letters, digits, ``.``, ``_``, ``-``), else a new one.

    Anything else is replaced rather than echoed, so a header can never inject text into a log line or a response.
    """
    given = request.headers.get(REQUEST_ID, "")
    return given if _SAFE_ID.fullmatch(given) else uuid.uuid4().hex


def _route_of(request: Request) -> str:
    """The matched route template (``/v1/ask``), or ``other`` for a path no route serves, so labels stay few."""
    route = request.scope.get("route")
    path = getattr(route, "path", None)
    return path if isinstance(path, str) else "other"


def _add_guard(api: FastAPI, max_body: int, measured: ApiMetrics) -> None:
    """Refuse oversized or unsized bodies, add safe response headers and a request id, and log one access line.

    The access line holds the method, path, status, duration and request id: never a token, a body or a question.
    """

    async def guarded(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
        length = request.headers.get("content-length")
        if length is not None and (not length.isdigit() or int(length) > max_body):
            return JSONResponse({"detail": f"the body is over {max_body} bytes"}, status_code=413)
        if request.method == "POST" and length is None:
            return JSONResponse({"detail": "a Content-Length header is required"}, status_code=411)
        return await call_next(request)

    @api.middleware("http")
    async def guard(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
        rid = request_id_of(request)
        token = request_id.set(rid)
        started = time.perf_counter()
        try:
            response = await guarded(request, call_next)
            response.headers["Cache-Control"] = "no-store"
            response.headers["X-Content-Type-Options"] = "nosniff"
            response.headers["Referrer-Policy"] = "no-referrer"
            # a JSON API: nothing may load, frame or run it in a page (OWASP REST Security Cheat Sheet)
            response.headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
            response.headers["X-Frame-Options"] = "DENY"
            if request.url.scheme == "https":
                response.headers["Strict-Transport-Security"] = "max-age=31536000"
            response.headers[REQUEST_ID] = rid
            measured.request(request.method, _route_of(request), response.status_code, time.perf_counter() - started)
            access_log.info(
                "%s %s %d %.1f ms",
                request.method,
                request.url.path,
                response.status_code,
                (time.perf_counter() - started) * 1000,
            )
            return response
        finally:
            request_id.reset(token)


def create_api(
    corpus: Corpus,
    verifier: TokenVerifier,
    membership: MembershipSource,
    principals: PrincipalMap,
    limits: ApiLimits | None = None,
    *,
    measured: ApiMetrics | None = None,
) -> FastAPI:
    """Build the API. Every request proves its identity; nothing is shared between requests but the ports.

    ``/healthz`` and ``/metrics`` need no token: they say nothing about users or documents, and the API binds to
    127.0.0.1 by default.
    """
    lim = limits or ApiLimits()
    counts = measured or ApiMetrics()
    requester = Gate(verifier, membership, principals, lim)
    bounded = Bounded(lim)
    api = FastAPI(title="kgpoc", docs_url=None, redoc_url=None, openapi_url=None)
    _add_guard(api, lim.max_body, counts)
    _add_error_handlers(api)

    @api.get("/healthz")
    def healthz() -> dict[str, str]:
        return {"status": "ok"}

    @api.get("/metrics")
    def metrics() -> Response:
        return Response(counts.render(), media_type=CONTENT_TYPE)

    @api.get("/v1/whoami")
    def whoami(who: Requester = Depends(requester)) -> dict[str, object]:  # noqa: B008, FAST002 - a closure dependency; Annotated would be a string under postponed annotations
        return {
            "user": who.user,
            "groups": sorted(who.groups),
            "caller": who.caller,
            "basis": who.basis,
            "membership": who.membership,
        }

    @api.post("/v1/ask")
    async def ask(body: AskBody, who: Requester = Depends(requester)) -> Response:  # noqa: B008, FAST002 - a closure dependency; Annotated would be a string under postponed annotations
        answer: DocAnswer = await bounded(lambda: corpus.ask(body.question, body.as_of, who))
        counts.answer(answer.rung.name.lower())
        return Response(json.dumps(asdict(answer), default=str), media_type="application/json")

    @api.post("/v1/search")
    async def search(body: SearchBody, who: Requester = Depends(requester)) -> dict[str, object]:  # noqa: B008, FAST002 - a closure dependency; Annotated would be a string under postponed annotations
        hits: list[Hit] = await bounded(lambda: corpus.search(body.query, body.mode, body.limit, body.as_of, who))
        return {"query": body.query, "hits": [json.loads(json.dumps(asdict(h), default=str)) for h in hits]}

    return api
