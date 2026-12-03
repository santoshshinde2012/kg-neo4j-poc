"""OpenID Connect login for the command line: device code (the default) and authorization code with PKCE.

Both flows use PKCE (S256), as the realm requires. The browser flow listens on 127.0.0.1 on a free port for one
redirect (RFC 8252), checks ``state``, and stops. No flow uses a password, and no token is printed or logged.
"""

from __future__ import annotations

import base64
import hashlib
import http.server
import secrets
import threading
import time
import urllib.parse
import webbrowser
from collections.abc import Callable
from typing import Any

from kg_poc.adapters.auth.http import Http, Reply, UrllibHttp
from kg_poc.adapters.auth.jwks import check_url
from kg_poc.auth.model import DevicePrompt, LoginError, Tokens

DEVICE_GRANT = "urn:ietf:params:oauth:grant-type:device_code"
SCOPE = "openid"
BROWSER_TIMEOUT = 300.0  # seconds to wait for the browser to come back
SLOW_DOWN_STEP = 5  # RFC 8628: add five seconds to the interval on slow_down
CALLBACK_PATH = "/callback"


def pkce_pair() -> tuple[str, str]:
    """Return a PKCE verifier and its S256 challenge (RFC 7636)."""
    verifier = secrets.token_urlsafe(64)
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    return verifier, base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


class OidcLogin:
    """The ``LoginFlow`` port against one issuer and one public client."""

    def __init__(
        self,
        issuer: str,
        client_id: str,
        *,
        http: Http | None = None,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.time,
        open_browser: Callable[[str], bool] = webbrowser.open,
        browser_timeout: float = BROWSER_TIMEOUT,
    ) -> None:
        """Create the login client. The discovery document is read on first use."""
        self._issuer = check_url(issuer.rstrip("/"), "KG_OIDC_ISSUER")
        self._client_id = client_id
        self._http = http or UrllibHttp()
        self._sleep = sleep
        self._clock = clock
        self._open_browser = open_browser
        self._browser_timeout = browser_timeout
        self._endpoints: dict[str, Any] | None = None

    # --- discovery ------------------------------------------------------------------------------------------------

    def endpoint(self, name: str) -> str:
        """An endpoint from the issuer's discovery document, checked to be https or loopback http."""
        if self._endpoints is None:
            reply = self._call(lambda: self._http.get(f"{self._issuer}/.well-known/openid-configuration"))
            if reply.status != 200 or reply.body.get("issuer") != self._issuer:
                raise LoginError(f"{self._issuer} is not an OpenID Connect issuer (is Keycloak up? ./run.sh auth up)")
            self._endpoints = reply.body
        value = self._endpoints.get(name)
        if not isinstance(value, str):
            raise LoginError(f"the issuer does not offer {name}")
        return check_url(value, name)

    # --- device code (RFC 8628) -----------------------------------------------------------------------------------

    def device(self, show: Callable[[DevicePrompt], None]) -> Tokens:
        """Ask for a device code, show where to approve it, then poll until approved, denied or expired."""
        verifier, challenge = pkce_pair()
        form = {"client_id": self._client_id, "scope": SCOPE}
        form |= {"code_challenge": challenge, "code_challenge_method": "S256"}
        reply = self._post("device_authorization_endpoint", form)
        body = reply.body
        if reply.status != 200 or not body.get("device_code"):
            raise LoginError(_error(reply, "the device login could not start"))
        expires_in = int(body.get("expires_in", 600))
        show(
            DevicePrompt(
                verification_uri=str(body.get("verification_uri", "")),
                user_code=str(body.get("user_code", "")),
                verification_uri_complete=str(body.get("verification_uri_complete", "")),
                expires_in=expires_in,
            )
        )
        interval = max(1, int(body.get("interval", 5)))
        deadline = self._clock() + expires_in
        poll = {"client_id": self._client_id, "grant_type": DEVICE_GRANT, "device_code": str(body["device_code"])}
        poll["code_verifier"] = verifier
        while self._clock() < deadline:
            self._sleep(interval)
            reply = self._post("token_endpoint", poll)
            if reply.status == 200:
                return self._tokens(reply)
            error = reply.body.get("error")
            if error == "authorization_pending":
                continue
            if error == "slow_down":
                interval += SLOW_DOWN_STEP
                continue
            if error == "access_denied":
                raise LoginError("the login was denied in the browser")
            if error == "expired_token":
                break
            raise LoginError(_error(reply, "the device login failed"))
        raise LoginError("the login code expired before it was approved; run the login again")

    # --- authorization code with PKCE on a loopback redirect (RFC 8252) ------------------------------------------

    def browser(self, show: Callable[[str], None]) -> Tokens:
        """Open the login page in the browser and wait for the one redirect back to 127.0.0.1."""
        verifier, challenge = pkce_pair()
        state = secrets.token_urlsafe(24)
        authorize = self.endpoint("authorization_endpoint")
        # RFC 9207: an issuer that says it sends ``iss`` must send its own; any ``iss`` must be this issuer's
        iss_required = bool((self._endpoints or {}).get("authorization_response_iss_parameter_supported"))
        catcher = _Callback(state, self._issuer, iss_required=iss_required)
        server = http.server.HTTPServer(("127.0.0.1", 0), catcher.handler())
        redirect = f"http://127.0.0.1:{server.server_address[1]}{CALLBACK_PATH}"
        query = {
            "client_id": self._client_id,
            "response_type": "code",
            "scope": SCOPE,
            "redirect_uri": redirect,
            "state": state,
            "code_challenge": challenge,
            "code_challenge_method": "S256",
        }
        url = f"{authorize}?{urllib.parse.urlencode(query)}"
        thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.2}, daemon=True)
        thread.start()
        try:
            show(url)
            self._open_browser(url)
            if not catcher.done.wait(self._browser_timeout):
                raise LoginError("the browser did not come back in time; run the login again")
        finally:
            server.shutdown()
            server.server_close()
        if catcher.error:
            raise LoginError(catcher.error)
        form = {
            "client_id": self._client_id,
            "grant_type": "authorization_code",
            "code": catcher.code,
            "redirect_uri": redirect,
            "code_verifier": verifier,
        }
        reply = self._post("token_endpoint", form)
        if reply.status != 200:
            raise LoginError(_error(reply, "the login code could not be exchanged"))
        return self._tokens(reply)

    # --- refresh and sign-out -------------------------------------------------------------------------------------

    def refresh(self, refresh_token: str) -> Tokens:
        """Exchange the refresh token (it rotates: the old one stops working)."""
        form = {"client_id": self._client_id, "grant_type": "refresh_token", "refresh_token": refresh_token}
        reply = self._post("token_endpoint", form)
        if reply.status != 200:
            raise LoginError(_error(reply, "the session could not be renewed"))
        return self._tokens(reply, keep_refresh=refresh_token)

    def revoke(self, refresh_token: str) -> None:
        """Revoke the refresh token, which ends its session (RFC 7009)."""
        form = {"client_id": self._client_id, "token": refresh_token, "token_type_hint": "refresh_token"}
        reply = self._post("revocation_endpoint", form)
        if reply.status != 200:
            raise LoginError(_error(reply, "the session could not be ended"))

    # --- helpers --------------------------------------------------------------------------------------------------

    def _post(self, endpoint: str, form: dict[str, str]) -> Reply:
        url = self.endpoint(endpoint)
        return self._call(lambda: self._http.post(url, form))

    def _call(self, send: Callable[[], Reply]) -> Reply:
        try:
            return send()
        except OSError as exc:
            name = exc.__class__.__name__
            raise LoginError(f"the identity provider at {self._issuer} did not answer ({name})") from exc

    def _tokens(self, reply: Reply, keep_refresh: str = "") -> Tokens:
        body, now = reply.body, self._clock()
        access = body.get("access_token")
        if not isinstance(access, str) or str(body.get("token_type", "")).lower() != "bearer":
            raise LoginError("the identity provider did not return a bearer access token")
        refresh_in = float(body.get("refresh_expires_in", 0) or 0)
        return Tokens(
            access_token=access,
            expires_at=now + float(body.get("expires_in", 60)),
            refresh_token=str(body.get("refresh_token") or keep_refresh),
            refresh_expires_at=now + refresh_in if refresh_in else 0.0,
        )


def _error(reply: Reply, what: str) -> str:
    """A readable message from an OAuth error reply. The description comes from the provider and holds no token."""
    code = reply.body.get("error") or f"HTTP {reply.status}"
    detail = reply.body.get("error_description")
    return f"{what}: {code}" + (f" ({detail})" if isinstance(detail, str) and detail else "")


class _Callback:
    """Catches the one redirect of the browser login."""

    def __init__(self, state: str, issuer: str = "", *, iss_required: bool = False) -> None:
        self.state = state
        self.issuer, self.iss_required = issuer, iss_required
        self.code = ""
        self.error = ""
        self.done = threading.Event()

    def handler(self) -> type[http.server.BaseHTTPRequestHandler]:
        catcher = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                parts = urllib.parse.urlsplit(self.path)
                if parts.path != CALLBACK_PATH:
                    self.send_error(404)
                    return
                query = urllib.parse.parse_qs(parts.query)
                first = {k: v[0] for k, v in query.items() if v}
                if not secrets.compare_digest(first.get("state", ""), catcher.state):
                    catcher.error = "the login answer did not match this login (state); run the login again"
                elif ("iss" in first or catcher.iss_required) and first.get("iss") != catcher.issuer:
                    catcher.error = "the login answer came from another issuer (iss); run the login again"
                elif "error" in first:
                    catcher.error = f"the login failed: {first['error']}"
                elif not first.get("code"):
                    catcher.error = "the login answer had no code"
                else:
                    catcher.code = first["code"]
                ok = not catcher.error
                self.send_response(200 if ok else 400)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                message = "Signed in. You can close this tab." if ok else "Sign-in failed. See the terminal."
                self.wfile.write(message.encode())
                catcher.done.set()

            def log_message(self, *args: object) -> None:
                """Keep the redirect (which carries the code) out of the terminal."""

        return Handler
