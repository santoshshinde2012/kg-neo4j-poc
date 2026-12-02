"""Neo4j connection helpers shared by the Neo4j adapters: timeouts, startup retries, clean close."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlparse

from neo4j import Driver, GraphDatabase, TrustCustomCAs
from neo4j.exceptions import AuthError, ServiceUnavailable

from kg_poc.config import ENCRYPTED_SCHEMES, is_local_host

log = logging.getLogger(__name__)

MAX_CONNECTION_LIFETIME_S = 1800.0  # recycle pooled connections so a restarted server is noticed
ACQUISITION_TIMEOUT_S = 30.0  # how long a query waits for a free pooled connection
BACKOFF_START_S = 0.5


@dataclass(frozen=True, slots=True)
class Neo4jSettings:
    """The Neo4j connection settings."""

    uri: str
    user: str
    password: str = ""
    database: str = "neo4j"
    connect_timeout: float = 10.0
    connect_retries: int = 3
    retry_seconds: float = 15.0
    ca_file: str = ""  # a CA certificate: encrypt Bolt and check the server certificate against it


def open_driver(settings: Neo4jSettings, sleep: Callable[[float], None] = time.sleep) -> Driver:
    """Open a driver and prove it works.

    Retries a server that is still starting (ServiceUnavailable, timeouts) with exponential backoff; a wrong
    password (AuthError) fails at once. The driver is closed if it never became usable.

    Every query already runs inside the driver's managed transactions, which retry transient errors (deadlocks,
    leader changes) for ``retry_seconds`` and only for operations that are safe to repeat.
    """
    encryption: dict[str, Any] = {}
    if settings.ca_file:
        encryption = {"encrypted": True, "trusted_certificates": TrustCustomCAs(settings.ca_file)}
    elif not is_local_host(settings.uri) and urlparse(settings.uri).scheme not in ENCRYPTED_SCHEMES:
        log.warning(
            "NEO4J_URI is not local and not encrypted; use bolt+s:// or neo4j+s:// outside a development laptop"
        )
    driver = GraphDatabase.driver(
        settings.uri,
        auth=(settings.user, settings.password),
        connection_timeout=settings.connect_timeout,
        connection_acquisition_timeout=ACQUISITION_TIMEOUT_S,
        max_connection_lifetime=MAX_CONNECTION_LIFETIME_S,
        max_transaction_retry_time=settings.retry_seconds,
        # reading a label or relationship type that has no data yet is normal here (a fresh graph), not a warning
        notifications_disabled_classifications=["UNRECOGNIZED"],
        **encryption,
    )
    delay = BACKOFF_START_S
    for attempt in range(1, settings.connect_retries + 1):
        try:
            driver.verify_connectivity()
        except AuthError:
            driver.close()
            raise
        except (ServiceUnavailable, ConnectionError) as exc:
            if attempt == settings.connect_retries:
                driver.close()
                raise
            log.warning(
                "Neo4j not ready (%s), retry %d of %d in %.1f s",
                exc.__class__.__name__,
                attempt,
                settings.connect_retries,
                delay,
            )
            sleep(delay)
            delay *= 2
        else:
            log.info("connected to Neo4j at %s (database %s)", settings.uri, settings.database)
            return driver
    driver.close()  # unreachable guard for connect_retries < 1
    raise ServiceUnavailable(f"could not connect to {settings.uri}")
