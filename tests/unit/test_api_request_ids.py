"""Every API response carries a request id, and one access line per request logs it without the token or question."""

from __future__ import annotations

import json
import logging
import re

import pytest
from fastapi.testclient import TestClient

from kg_poc.api.app import REQUEST_ID, ApiLimits, Corpus, create_api
from kg_poc.auth.membership import TokenMembership
from kg_poc.auth.principals import PrincipalMap
from kg_poc.auth.verify import JwtVerifier
from kg_poc.logging_config import JsonFormatter, request_id
from tests.tokens import AUDIENCE, ISSUER, FakeIssuer


def _unused(*_args: object) -> None:
    raise AssertionError("not called in these tests")


@pytest.fixture
def client() -> TestClient:
    verifier = JwtVerifier(FakeIssuer(), issuer=ISSUER, audience=AUDIENCE)
    corpus = Corpus(ask=_unused, search=_unused)  # type: ignore[arg-type]
    return TestClient(create_api(corpus, verifier, TokenMembership(), PrincipalMap(), ApiLimits()))


def test_a_new_request_id_is_made_when_the_caller_sends_none(client: TestClient) -> None:
    first = client.get("/healthz").headers[REQUEST_ID]
    second = client.get("/healthz").headers[REQUEST_ID]
    assert re.fullmatch(r"[0-9a-f]{32}", first)
    assert first != second


def test_a_plain_caller_id_is_kept(client: TestClient) -> None:
    assert client.get("/healthz", headers={REQUEST_ID: "trace-42.a_b"}).headers[REQUEST_ID] == "trace-42.a_b"


@pytest.mark.parametrize("given", ["has space", "x" * 65, "new\\nline", "", "<script>"])
def test_an_unsafe_caller_id_is_replaced(client: TestClient, given: str) -> None:
    got = client.get("/healthz", headers={REQUEST_ID: given}).headers[REQUEST_ID]
    assert got != given
    assert re.fullmatch(r"[0-9a-f]{32}", got)


def test_refused_requests_carry_an_id_too(client: TestClient) -> None:
    refused = client.post("/v1/ask", content=b"x" * 20_000, headers={"Content-Type": "application/json"})
    assert refused.status_code == 413
    assert refused.headers[REQUEST_ID]
    assert client.get("/v1/whoami", headers={"Authorization": "Bearer nope"}).headers[REQUEST_ID]


def test_one_access_line_without_the_token_or_the_question(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO, logger="kg_poc.api.access")
    response = client.post(
        "/v1/ask",
        json={"question": "secret question text"},
        headers={"Authorization": "Bearer not-a-real-token", REQUEST_ID: "rid-1"},
    )
    lines = [r for r in caplog.records if r.name == "kg_poc.api.access"]
    assert len(lines) == 1
    message = lines[0].getMessage()
    assert re.fullmatch(r"POST /v1/ask 401 \d+\.\d ms", message)
    assert response.headers[REQUEST_ID] == "rid-1"
    assert "not-a-real-token" not in caplog.text
    assert "secret question text" not in caplog.text


def test_json_lines_carry_the_request_id_while_it_is_set() -> None:
    record = logging.LogRecord("kg_poc", logging.INFO, __file__, 1, "hello", None, None)
    assert "request_id" not in json.loads(JsonFormatter().format(record))
    token = request_id.set("rid-7")
    try:
        assert json.loads(JsonFormatter().format(record))["request_id"] == "rid-7"
    finally:
        request_id.reset(token)
