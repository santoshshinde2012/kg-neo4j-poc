"""Development TLS: the certificates, the settings that use them, the Bolt driver and the API server."""

from __future__ import annotations

import argparse
import ipaddress
from pathlib import Path
from typing import Any

import pytest
from cryptography import x509
from cryptography.hazmat.primitives.asymmetric import ec
from neo4j import TrustCustomCAs

from kg_poc import tls
from kg_poc.adapters import neo4j_common
from kg_poc.cli import serve
from kg_poc.config import ConfigError, Settings
from tests.unit.test_production_readiness import FakeDriver, _fake_driver

COMPOSE_TLS = Path(__file__).resolve().parents[2] / "deploy" / "tls" / "compose.tls.yml"


def test_the_server_certificate_is_signed_by_the_ca_for_localhost(tmp_path: Path) -> None:
    ca_path, cert_path, key_path = tls.make_dev_certs(tmp_path / "tls")
    ca = x509.load_pem_x509_certificate(ca_path.read_bytes())
    cert = x509.load_pem_x509_certificate(cert_path.read_bytes())
    cert.verify_directly_issued_by(ca)
    assert ca.extensions.get_extension_for_class(x509.BasicConstraints).value.ca
    alt = cert.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
    assert alt.get_values_for_type(x509.DNSName) == ["localhost"]
    assert alt.get_values_for_type(x509.IPAddress) == [ipaddress.ip_address("127.0.0.1")]
    assert (cert.not_valid_after_utc - cert.not_valid_before_utc).days == tls.VALID_DAYS
    assert key_path.read_text().startswith("-----BEGIN PRIVATE KEY-----")
    assert sorted(p.name for p in (tmp_path / "tls").iterdir()) == ["ca.crt", "server.crt", "server.key"]  # no CA key
    assert isinstance(cert.public_key(), ec.EllipticCurvePublicKey)


def test_the_command_writes_to_the_folder(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert tls.main([str(tmp_path)]) == 0
    assert "valid 90 days, for localhost, 127.0.0.1" in capsys.readouterr().out
    assert (tmp_path / "server.crt").is_file()


def test_tls_settings_are_checked(tmp_path: Path) -> None:
    ca, cert, key = tls.make_dev_certs(tmp_path)
    good = Settings.from_env({"NEO4J_CA_FILE": str(ca), "KG_API_TLS_CERT": str(cert), "KG_API_TLS_KEY": str(key)})
    assert (good.neo4j_ca_file, good.api_tls_cert, good.api_tls_key) == (str(ca), str(cert), str(key))
    assert not [p for p in good.problems() if "TLS" in p or "CA_FILE" in p]
    problems = Settings(
        neo4j_ca_file=str(tmp_path / "missing.crt"), neo4j_uri="bolt+s://localhost:17687", api_tls_cert=str(cert)
    ).problems()
    assert any("NEO4J_CA_FILE" in p and "is not a file" in p for p in problems)
    assert any("needs NEO4J_URI with bolt:// or neo4j://" in p for p in problems)
    assert any("set both or neither" in p for p in problems)
    missing = Settings(api_tls_cert=str(tmp_path / "x.crt"), api_tls_key=str(key)).problems()
    assert any("KG_API_TLS_CERT" in p and "is not a file" in p for p in missing)
    with pytest.raises(ConfigError, match="set both or neither"):
        Settings.from_env({"KG_API_TLS_CERT": str(cert)})


def test_a_ca_file_encrypts_bolt_and_checks_the_certificate(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    ca, _, _ = tls.make_dev_certs(tmp_path)
    seen = _fake_driver(monkeypatch, FakeDriver([]))
    neo4j_common.open_driver(neo4j_common.Neo4jSettings("bolt://db.example:7687", "neo4j", "pw", ca_file=str(ca)))
    assert seen["encrypted"] is True
    assert isinstance(seen["trusted_certificates"], TrustCustomCAs)
    plain = _fake_driver(monkeypatch, FakeDriver([]))
    neo4j_common.open_driver(neo4j_common.Neo4jSettings("bolt://localhost:7687", "neo4j", "pw"))
    assert "encrypted" not in plain


def test_serve_speaks_https_when_given_a_certificate(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    _, cert, key = tls.make_dev_certs(tmp_path)
    seen: dict[str, Any] = {}
    monkeypatch.setattr("uvicorn.run", lambda _app, **kw: seen.update(kw))
    monkeypatch.setattr(serve, "build_api", lambda _app: object())

    class FakeApp:
        settings = Settings(api_tls_cert=str(cert), api_tls_key=str(key))

    assert serve.run_serve(argparse.Namespace(host=None, port=None), FakeApp()) == 0  # type: ignore[arg-type]
    assert (seen["ssl_certfile"], seen["ssl_keyfile"]) == (str(cert), str(key))
    assert seen["timeout_graceful_shutdown"] == 10  # in-flight requests finish on SIGTERM, then the server stops
    FakeApp.settings = Settings()
    serve.run_serve(argparse.Namespace(host=None, port=None), FakeApp())  # type: ignore[arg-type]
    assert seen["ssl_certfile"] is None


def test_the_compose_overlay_requires_tls_on_bolt() -> None:
    text = COMPOSE_TLS.read_text()
    assert "NEO4J_server_bolt_tls__level: REQUIRED" in text
    assert "./.state/tls:/ssl/bolt:ro" in text
    assert "neo4j+ssc://localhost:7687" in text  # the health check speaks TLS too
