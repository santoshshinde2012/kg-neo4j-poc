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
