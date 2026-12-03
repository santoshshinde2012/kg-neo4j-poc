"""``kgpoc serve``: run the HTTP API in front of the wired application."""

from __future__ import annotations

import argparse
from typing import Any

import uvicorn

from kg_poc.composition import App
from kg_poc.wiring.api import build_api


def add_serve_parser(sub: Any) -> None:
    """Register ``serve``."""
    serve = sub.add_parser("serve", help="run the HTTP API (bearer tokens from Keycloak; see docs/sign-in.md)")
    serve.add_argument("--host", help="listen address (default: KG_API_HOST, 127.0.0.1)")
    serve.add_argument("--port", type=int, help="listen port (default: KG_API_PORT, 18000)")


def run_serve(args: argparse.Namespace, app: App) -> int:
    """Serve until interrupted."""
    host = args.host or app.settings.api_host
    port = args.port or app.settings.api_port
    s = app.settings
    scheme = "https" if s.api_tls_cert else "http"
    print(f"kgpoc API on {scheme}://{host}:{port} (issuer {s.oidc_issuer}); Ctrl-C stops it")
    uvicorn.run(
        build_api(app),
        host=host,
        port=port,
        log_level=app.settings.log_level.lower(),
        server_header=False,
        proxy_headers=False,
        timeout_keep_alive=5,
        timeout_graceful_shutdown=10,  # on SIGTERM or Ctrl-C: finish in-flight requests for 10 s, then stop
        limit_concurrency=64,
        ssl_certfile=s.api_tls_cert or None,
        ssl_keyfile=s.api_tls_key or None,
    )
    return 0
