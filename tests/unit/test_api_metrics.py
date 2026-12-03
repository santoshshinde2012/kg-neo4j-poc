"""The /metrics endpoint: Prometheus text, route templates as labels, answers by rung, nothing about users."""

from __future__ import annotations

import re

from fastapi.testclient import TestClient

from kg_poc.api.app import ApiLimits, create_api
from kg_poc.api.metrics import BUCKETS, ApiMetrics
from kg_poc.auth.membership import TokenMembership
from kg_poc.auth.principals import PrincipalMap
from kg_poc.auth.verify import JwtVerifier
from kg_poc.composition import App
from kg_poc.wiring.api import corpus_of
from tests.tokens import AUDIENCE, ISSUER, FakeIssuer
from tests.unit.test_api import app, idp  # noqa: F401 - the shared fixtures

LINE = re.compile(r"^(# (HELP|TYPE) .+|[a-z_]+(\{[^}]*\})? [0-9.e+-]+)$")


def test_the_registry_renders_counters_and_a_histogram() -> None:
    m = ApiMetrics()
    m.request("GET", "/healthz", 200, 0.003)
    m.request("GET", "/healthz", 200, 0.2)
    m.request("POST", "/v1/ask", 401, 0.004)
    m.answer("answer")
    m.answer("decline")
    m.answer("answer")
    text = m.render()
    assert all(LINE.match(line) for line in text.splitlines()), text
    assert 'kgpoc_http_requests_total{method="GET",route="/healthz",status="200"} 2' in text
    assert 'kgpoc_http_requests_total{method="POST",route="/v1/ask",status="401"} 1' in text
    assert 'kgpoc_http_request_duration_seconds_bucket{method="GET",route="/healthz",le="0.005"} 1' in text
    assert 'kgpoc_http_request_duration_seconds_bucket{method="GET",route="/healthz",le="0.25"} 2' in text
    assert 'kgpoc_http_request_duration_seconds_bucket{method="GET",route="/healthz",le="+Inf"} 2' in text
    assert 'kgpoc_http_request_duration_seconds_count{method="GET",route="/healthz"} 2' in text
    assert 'kgpoc_http_request_duration_seconds_sum{method="GET",route="/healthz"} 0.203000' in text
    assert 'kgpoc_answers_total{rung="answer"} 2' in text
    assert len([b for b in text.splitlines() if "_bucket" in b]) == 2 * (len(BUCKETS) + 1)


def test_label_values_are_escaped() -> None:
    m = ApiMetrics()
    m.request("GET", 'a"b\\c', 200, 0.0)
    assert 'route="a\\"b\\\\c"' in m.render()


def test_the_api_counts_requests_and_answers(app: App, idp: FakeIssuer) -> None:  # noqa: F811
    measured = ApiMetrics()
    verifier = JwtVerifier(idp, issuer=ISSUER, audience=AUDIENCE)
    api = create_api(corpus_of(app), verifier, TokenMembership(), PrincipalMap(), ApiLimits(), measured=measured)
    client = TestClient(api)
    token = idp.token(idp.claims("santosh", ("procurement",)))
    assert (
        client.post(
            "/v1/ask", json={"question": "Who supplies Sensor-Y?"}, headers={"Authorization": f"Bearer {token}"}
        ).status_code
        == 200
    )
    assert (
        client.post("/v1/ask", json={"question": "x"}, headers={"Authorization": "Bearer not.a.jwt"}).status_code == 401
    )
    assert client.get("/v1/nothing/here/12345").status_code == 404
    response = client.get("/metrics")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/plain; version=0.0.4")
    text = response.text
    assert 'route="/v1/ask",status="200"} 1' in text
    assert 'route="/v1/ask",status="401"} 1' in text
    assert 'route="other",status="404"} 1' in text  # never the raw path
    assert "kgpoc_answers_total{rung=" in text
    assert "santosh" not in text
    assert "Sensor-Y" not in text
    assert token not in text
