"""HTTPS to the issuer: the auth-prod profile's local CA is trusted through KG_OIDC_CA_FILE, and nothing else is."""

from __future__ import annotations

import ssl
import threading
import urllib.error
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

from kg_poc.adapters.auth.http import Reply, UrllibHttp
from kg_poc.config import ConfigError, Settings
from kg_poc.tls import make_dev_certs
from kg_poc.wiring.auth import issuer_http


@pytest.fixture
def https_server(tmp_path: Path) -> Iterator[tuple[str, Path]]:
    """A loopback HTTPS server with a certificate from a fresh local CA (the one ./run.sh auth init makes)."""
    ca, cert, key = make_dev_certs(tmp_path / "tls")

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b'{"issuer": "ok"}')

        def log_message(self, *args: object) -> None:
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(cert, key)
    server.socket = context.wrap_socket(server.socket, server_side=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield f"https://127.0.0.1:{server.server_address[1]}", ca
    finally:
        server.shutdown()
        server.server_close()


def test_the_ca_bundle_makes_the_local_issuer_trusted(https_server: tuple[str, Path]) -> None:
    base, ca = https_server
    assert UrllibHttp(timeout=5, ca_file=str(ca)).get(f"{base}/x") == Reply(200, {"issuer": "ok"})


def test_without_the_bundle_the_local_certificate_is_refused(https_server: tuple[str, Path]) -> None:
    base, _ca = https_server
    with pytest.raises(urllib.error.URLError, match="CERTIFICATE_VERIFY_FAILED"):
        UrllibHttp(timeout=5).get(f"{base}/x")


def test_the_host_name_is_still_checked(https_server: tuple[str, Path], tmp_path: Path) -> None:
    """A certificate from another local CA is refused even with a CA bundle set."""
    base, _ca = https_server
    other, _cert, _key = make_dev_certs(tmp_path / "other")
    with pytest.raises(urllib.error.URLError, match="CERTIFICATE_VERIFY_FAILED"):
        UrllibHttp(timeout=5, ca_file=str(other)).get(f"{base}/x")


def test_the_app_wiring_passes_the_ca_file_to_the_issuer_client(https_server: tuple[str, Path]) -> None:
    base, ca = https_server
    settings = Settings.from_env({"KG_OIDC_ISSUER": f"{base}/realms/kgpoc", "KG_OIDC_CA_FILE": str(ca)})
    assert settings.oidc_ca_file == str(ca)
    assert issuer_http(settings).get(f"{base}/x").status == 200


def test_a_missing_ca_file_is_reported_with_the_fix(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match=r"KG_OIDC_CA_FILE .* is not a file \(./run.sh auth init makes one\)"):
        Settings.from_env({"KG_OIDC_CA_FILE": str(tmp_path / "missing.crt")})
