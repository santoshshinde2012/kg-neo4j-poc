"""``kgpoc auth``: sign in to Keycloak, show who you are signed in as, sign out.

Sign-in needs no database, so these commands run before the App is built. The tokens go to the system credential
store (the macOS Keychain); nothing here prints a token.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from typing import Any

from kg_poc.auth.model import DevicePrompt, Identity
from kg_poc.auth.session import LoginMethod
from kg_poc.config import Settings
from kg_poc.wiring.auth import SignInKit, build_sign_in


def add_auth_parser(sub: Any) -> None:
    """Register ``auth login``, ``auth logout`` and ``auth whoami``."""
    auth = sub.add_parser("auth", help="sign in to Keycloak, show who you are signed in as, sign out")
    actions = auth.add_subparsers(dest="auth_command", required=True)
    login = actions.add_parser("login", help="sign in (device code by default: approve in any browser)")
    login.add_argument(
        "--browser", action="store_true", help="sign in in this machine's browser instead (PKCE, 127.0.0.1 redirect)"
    )
    actions.add_parser("logout", help="end the session at Keycloak and remove the tokens from the credential store")
    whoami = actions.add_parser("whoami", help="the signed-in user and groups, read from a checked access token")
    whoami.add_argument("--json", action="store_true")


def _show_device(prompt: DevicePrompt) -> None:
    """Tell the person where to approve the login. The code is not secret; it only matches the two screens."""
    print("To sign in, open this page in a browser and approve the login:", file=sys.stderr)
    print(f"  {prompt.verification_uri_complete or prompt.verification_uri}", file=sys.stderr)
    minutes = prompt.expires_in // 60
    print(f"and check that it shows the code {prompt.user_code} (valid for {minutes} minutes).", file=sys.stderr)
    print("Waiting for approval...", file=sys.stderr)


def _show_url(url: str) -> None:
    """Print the login URL in case the browser does not open by itself."""
    print("Opening the login page in your browser. If it does not open, visit:", file=sys.stderr)
    print(f"  {url}", file=sys.stderr)


def describe(who: Identity) -> str:
    """The identity as readable lines (no token)."""
    expires = time.strftime("%Y-%m-%d %H:%M:%S %Z", time.localtime(who.expires_at))
    return "\n".join(
        [
            f"signed in as {who.username} (id {who.subject})",
            f"groups:  {', '.join(sorted(who.groups)) or '(none)'}",
            f"issuer:  {who.issuer}",
            f"client:  {who.client}",
            f"access token valid until {expires} (renewed on use while the session lasts)",
        ]
    )


def identity_json(who: Identity) -> dict[str, object]:
    """The identity as JSON."""
    return {
        "username": who.username,
        "subject": who.subject,
        "groups": sorted(who.groups),
        "issuer": who.issuer,
        "client": who.client,
        "expires_at": who.expires_at,
    }


def run_auth(args: argparse.Namespace, settings: Settings, kit: SignInKit | None = None) -> int:
    """Run one ``auth`` action."""
    kit = kit or build_sign_in(settings)
    if args.auth_command == "login":
        method: LoginMethod = "browser" if args.browser else "device"
        who = kit.session.login(method, show_device=_show_device, show_url=_show_url)
        print(describe(who))
        return 0
    if args.auth_command == "logout":
        print("signed out" if kit.session.logout() else "not signed in")
        return 0
    who = kit.session.identity()
    print(json.dumps(identity_json(who), indent=2) if args.json else describe(who))
    return 0
