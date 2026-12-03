"""Helper for the sign-in capture (scripts/capture_sign_in.sh): sign in the demo users, ask through the HTTP API, and
change a group in Keycloak as an administrator would.

    uv run python scripts/sign_in_probe.py approve LOG USER      approve the device login printed in LOG, as USER
    uv run python scripts/sign_in_probe.py token USER...         a device login per user, approved in a scripted browser
    uv run python scripts/sign_in_probe.py whoami USER           what the API says about USER's token
    uv run python scripts/sign_in_probe.py ask "QUESTION" USER...  the same question as each user, through the API
    uv run python scripts/sign_in_probe.py raw-ask TOKEN "QUESTION" the API's reply to any bearer value
    uv run python scripts/sign_in_probe.py group USER add|remove /PATH   change a membership in Keycloak (admin API)
    uv run python scripts/sign_in_probe.py forget                remove the saved tokens

The demo users and their made-up passwords come from deploy/keycloak/kgpoc-realm.json; the administrator password comes
from the environment or .env (KEYCLOAK_ADMIN_PASSWORD). Nothing here prints a password or a token. The tokens of a run
are kept in a private temporary folder (mode 700, files 600) and removed by ``forget``.
"""

from __future__ import annotations

import json
import os
import re
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

import localenv
from keycloak_browser import sign_in
from kg_poc.adapters.auth.oidc import OidcLogin
from kg_poc.auth.model import DevicePrompt

ROOT = Path(__file__).resolve().parent.parent
REALM_FILE = ROOT / "deploy" / "keycloak" / "kgpoc-realm.json"
TOKENS = Path(tempfile.gettempdir()) / f"kgpoc-sign-in-demo-{os.getuid()}"
DEVICE_URL = re.compile(r"(https?://\S+/device\?user_code=[\w-]+)")


def issuer() -> str:
    port = localenv.env("KEYCLOAK_PORT", "18080")
    return localenv.env("KG_OIDC_ISSUER", f"http://127.0.0.1:{port}/realms/kgpoc").rstrip("/")


def api() -> str:
    return f"http://127.0.0.1:{localenv.env('KG_API_PORT', '18000')}"


def demo_password(user: str) -> str:
    realm = json.loads(REALM_FILE.read_text(encoding="utf-8"))
    for entry in realm["users"]:
        if entry["username"] == user:
            return str(entry["credentials"][0]["value"])
    raise SystemExit(f"{user} is not a demo user of the realm file")


def _request(method: str, url: str, body: Any = None, token: str = "") -> tuple[int, Any]:
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(url, data=data, method=method, headers=headers)  # noqa: S310 - loopback only
    try:
        with urllib.request.urlopen(request, timeout=60) as reply:  # noqa: S310
            raw = reply.read()
            return reply.status, json.loads(raw) if raw.strip() else {}
    except urllib.error.HTTPError as err:
        raw = err.read()
        try:
            return err.code, json.loads(raw)
        except ValueError:
            return err.code, {"detail": raw.decode(errors="replace")}


# --- signing in ------------------------------------------------------------------------------------------------------


def approve(log: str, user: str) -> int:
    """Wait for the device page in the log of ``./run.sh auth login`` and approve it as ``user``."""
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        found = DEVICE_URL.search(Path(log).read_text(encoding="utf-8")) if Path(log).is_file() else None
        if found:
            sign_in(found.group(1), user, demo_password(user))
            return 0
        time.sleep(0.5)
    print("no device login appeared in the log", file=sys.stderr)
    return 1


def token(users: list[str]) -> int:
    TOKENS.mkdir(mode=0o700, exist_ok=True)
    login = OidcLogin(issuer(), localenv.env("KG_OIDC_CLIENT", "kgpoc-cli"))
    for user in users:

        def show(prompt: DevicePrompt, user: str = user) -> None:
            url = prompt.verification_uri_complete
            threading.Thread(target=sign_in, args=(url, user, demo_password(user)), daemon=True).start()

        tokens = login.device(show)
        path = TOKENS / f"{user}.token"
        path.touch(mode=0o600)
        path.write_text(tokens.access_token, encoding="utf-8")
        print(f"{user}: signed in with a device login, approved in the browser (the token is kept for this run only)")
    return 0


def _token_of(user: str) -> str:
    path = TOKENS / f"{user}.token"
    if not path.is_file():
        raise SystemExit(f"{user} has no token; run: sign_in_probe.py token {user}")
    return path.read_text(encoding="utf-8").strip()


def forget() -> int:
    for path in TOKENS.glob("*.token"):
        path.unlink()
    if TOKENS.is_dir():
        TOKENS.rmdir()
    print("the demo tokens are deleted")
    return 0


# --- asking through the API ------------------------------------------------------------------------------------------


def whoami(user: str) -> int:
    status, body = _request("GET", f"{api()}/v1/whoami", token=_token_of(user))
    print(f"HTTP {status}")
    print(json.dumps(body, indent=2))
    return 0


def _short(text: str, width: int = 100) -> str:
    line = " ".join(text.split())
    return line if len(line) <= width else line[: width - 3] + "..."


def _describe(user: str, status: int, body: Any) -> list[str]:
    if status != 200:
        return [f"{user:<7} HTTP {status}  {body.get('detail', body)}"]
    sources = sorted({e["doc_id"] for e in body.get("evidence", []) if e.get("doc_id")})
    return [
        f"{user:<7} HTTP 200  {body['rung'].upper()}",
        f"        sources: {', '.join(sources) or '(none)'}",
        f"        answer:  {_short(body['text'])}",
    ]


def ask(question: str, users: list[str]) -> int:
    print(f"question: {question}")
    for user in users:
        status, body = _request("POST", f"{api()}/v1/ask", {"question": question}, _token_of(user))
        print("\n".join(_describe(user, status, body)))
    return 0


def raw_ask(bearer: str, question: str) -> int:
    status, body = _request("POST", f"{api()}/v1/ask", {"question": question}, bearer)
    print(f"HTTP {status}  {body.get('detail', '') if isinstance(body, dict) else body}")
    return 0


# --- the administrator, in Keycloak ----------------------------------------------------------------------------------


def _admin_token() -> str:
    base = issuer().split("/realms/")[0]
    form = {
        "grant_type": "password",
        "client_id": "admin-cli",
        "username": localenv.env("KEYCLOAK_ADMIN_USER", "kgpoc-admin"),
        "password": localenv.env("KEYCLOAK_ADMIN_PASSWORD", ""),
    }
    request = urllib.request.Request(  # noqa: S310 - loopback only
        f"{base}/realms/master/protocol/openid-connect/token", data=urllib.parse.urlencode(form).encode()
    )
    with urllib.request.urlopen(request, timeout=30) as reply:  # noqa: S310
        return str(json.loads(reply.read())["access_token"])


def group(user: str, action: str, path: str) -> int:
    admin = issuer().replace("/realms/", "/admin/realms/")
    tok = _admin_token()
    _, users = _request("GET", f"{admin}/users?username={urllib.parse.quote(user)}&exact=true", token=tok)
    _, grp = _request("GET", f"{admin}/group-by-path/{path.lstrip('/')}", token=tok)
    status, _ = _request(
        "PUT" if action == "add" else "DELETE", f"{admin}/users/{users[0]['id']}/groups/{grp['id']}", token=tok
    )
    if status != 204:
        print(f"Keycloak answered HTTP {status}", file=sys.stderr)
        return 1
    print(f"Keycloak: {user} {'added to' if action == 'add' else 'removed from'} {path} by the administrator")
    _, now = _request("GET", f"{admin}/users/{users[0]['id']}/groups", token=tok)
    print(f"Keycloak: {user} is now in {', '.join(sorted(g['path'] for g in now)) or '(no groups)'}")
    return 0


def main(argv: list[str]) -> int:
    commands: dict[str, tuple[int, Any]] = {  # name: (smallest argument count, handler)
        "approve": (2, lambda a: approve(a[0], a[1])),
        "token": (1, token),
        "whoami": (1, lambda a: whoami(a[0])),
        "ask": (2, lambda a: ask(a[0], a[1:])),
        "raw-ask": (2, lambda a: raw_ask(a[0], a[1])),
        "group": (3, lambda a: group(a[0], a[1], a[2]) if a[1] in ("add", "remove") else 2),
        "forget": (0, lambda _a: forget()),
    }
    name, args = (argv[0], argv[1:]) if argv else ("", [])
    if name in commands and len(args) >= commands[name][0]:
        return int(commands[name][1](args))
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
