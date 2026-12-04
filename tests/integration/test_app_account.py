"""The answering path on a real Neo4j: its own account, every query a read, and no way in except through loopback.

Neo4j Community has no roles, so these tests prove what Community can enforce: the read access mode the server
checks per transaction, and ports that only this machine can reach. They do not (and cannot) prove that the account
is limited inside the database; with Enterprise or Aura a reader role is the full fix (docs/operations.md).
"""

from __future__ import annotations

import os
import secrets
import socket
from collections.abc import Iterator
from dataclasses import replace

import pytest
from neo4j import Driver
from neo4j.exceptions import ClientError

from kg_poc.adapters.clock import FixedClock
from kg_poc.adapters.neo4j_readonly import ReadOnlyError
from kg_poc.composition import App, build_app
from kg_poc.config import Settings
from kg_poc.domain.answers import AnswerStatus
from kg_poc.domain.questions import UseContext
from tests.helpers import V1

pytestmark = pytest.mark.integration

ACCOUNT = "kgpoc_it_app"


@pytest.fixture
def answering_app(settings: Settings, driver: Driver, neo4j_app: App) -> Iterator[App]:
    """V1 published as the administrator, then an app wired the way ./run.sh ask and api wire it."""
    assert neo4j_app.releases.publish(V1).activated
    password = secrets.token_urlsafe(24)
    create = f"CREATE OR REPLACE USER {ACCOUNT} SET PLAINTEXT PASSWORD $pw CHANGE NOT REQUIRED"
    driver.execute_query(create, pw=password, database_="system")
    try:
        with build_app(
            replace(settings, neo4j_user=ACCOUNT, neo4j_password=password, neo4j_read_only=True), FixedClock()
        ) as app:
            yield app
    finally:
        driver.execute_query(f"DROP USER {ACCOUNT} IF EXISTS", database_="system")


def test_the_answering_account_answers_questions(answering_app: App) -> None:
    question = "Which appliances can cook Chicken wings in Convection mode, and at what temperature?"
    answer = answering_app.answerer.answer(question, UseContext(region="EU", accessory="Wire rack"))
    assert answer.status is AnswerStatus.ANSWERED
    assert {f.instruction.appliance_id for f in answer.findings} == {"HO-600", "CO-450"}


def test_the_answering_account_cannot_write_through_any_app_path(answering_app: App, driver: Driver) -> None:
    before = driver.execute_query("MATCH (n) RETURN count(n) AS n").records[0]["n"]
    with pytest.raises((ReadOnlyError, ClientError)):
        answering_app.releases.publish(V1)
    with pytest.raises(ClientError, match=r"(?i)read access mode"):
        answering_app.reset()
    with pytest.raises(ClientError, match=r"(?i)read access mode"):
        answering_app.releases.ensure_schema()
    after = driver.execute_query("MATCH (n) RETURN count(n) AS n").records[0]["n"]
    assert after == before, "nothing was written or deleted by the answering app"


def _non_loopback_address() -> str | None:
    """This machine's address on its network (no packet is sent), or None when it has none."""
    probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        probe.connect(("192.0.2.1", 9))  # TEST-NET-1: routing only, nothing is sent
        address = str(probe.getsockname()[0])
    except OSError:
        return None
    finally:
        probe.close()
    return None if address.startswith("127.") else address


def test_bolt_and_browser_are_not_reachable_from_the_network() -> None:
    """The unfiltered paths (Bolt, the HTTP API and Neo4j Browser) answer on 127.0.0.1 only, never on the LAN."""
    address = _non_loopback_address()
    if address is None:
        pytest.skip("this machine has no non-loopback IPv4 address to try")
    ports = {
        "bolt": int(os.environ.get("NEO4J_TEST_BOLT_PORT", "17688")),
        "http": int(os.environ.get("NEO4J_TEST_HTTP_PORT", "17475")),
    }
    for name, port in ports.items():
        with socket.create_connection(("127.0.0.1", port), timeout=5):
            pass  # reachable from this machine
        refused = (ConnectionRefusedError, TimeoutError)
        with pytest.raises(refused), socket.create_connection((address, port), timeout=3):
            pytest.fail(f"{name} port {port} answers on {address}")
