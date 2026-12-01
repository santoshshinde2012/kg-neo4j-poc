"""Live group membership from Keycloak's admin REST API, read by the ``kgpoc-sync`` service account.

The account has one role, ``view-users`` of ``realm-management``, and the ``kc-admin-api`` scope that Keycloak 26.8
requires for an admin API audience. It can read a user and the user's groups and change nothing. Its secret comes from
the environment (``KG_SYNC_CLIENT_SECRET``); its token is kept in memory only.
"""

from __future__ import annotations

import threading
import time
import urllib.parse
from collections.abc import Callable
from typing import Any

from kg_poc.adapters.auth.http import Http, UrllibHttp
from kg_poc.adapters.auth.jwks import check_url
from kg_poc.auth.membership import Membership
from kg_poc.auth.model import AuthError, Identity

TOKEN_MARGIN = 30.0  # seconds: a service token closer than this to expiry is replaced


def admin_base(issuer: str) -> str:
    """``https://host/realms/NAME`` becomes ``https://host/admin/realms/NAME``."""
    head, sep, realm = issuer.rstrip("/").rpartition("/realms/")
    if not sep or not realm or "/" in realm:
        raise ValueError(f"'{issuer}' is not a Keycloak realm issuer (.../realms/NAME)")
    return f"{head}/admin/realms/{realm}"


class KeycloakMembership:
    """The ``MembershipSource`` port on the Keycloak admin API."""

    def __init__(
        self,
        issuer: str,
        client_id: str,
        client_secret: str,
        *,
        http: Http | None = None,
        clock: Callable[[], float] = time.time,
    ) -> None:
        """Create the source. Nothing is called before the first question."""
        self._issuer = check_url(issuer.rstrip("/"), "KG_OIDC_ISSUER")
        self._base = admin_base(self._issuer)
        self._client_id = client_id
        self._secret = client_secret
        self._http = http or UrllibHttp()
        self._clock = clock
        self._token = ""
        self._token_expires = 0.0
        self._lock = threading.Lock()

    def membership(self, identity: Identity) -> Membership:
        """Read the user's enabled flag and group paths."""
        user_id = urllib.parse.quote(identity.subject, safe="")
        user = self._get(f"{self._base}/users/{user_id}")
        if user is None:
            return Membership(enabled=False, groups=frozenset(), mode="live")
        groups = self._get(f"{self._base}/users/{user_id}/groups?briefRepresentation=true&max=1000")
        items = groups.get("items", []) if groups else []
        paths = frozenset(str(g["path"]) for g in items if isinstance(g, dict) and g.get("path"))
        return Membership(enabled=bool(user.get("enabled", False)), groups=paths, mode="live")

    def _get(self, url: str) -> dict[str, Any] | None:
        try:
            reply = self._http.get(url, headers={"Authorization": f"Bearer {self._service_token()}"})
        except OSError as exc:
            raise AuthError(
                f"group membership could not be checked: Keycloak did not answer ({exc.__class__.__name__})"
            ) from exc
        if reply.status == 404:
            return None
        if reply.status == 401:
            with self._lock:
                self._token = ""
        if reply.status != 200:
            raise AuthError(f"group membership could not be checked: the admin API answered HTTP {reply.status}")
        return reply.body

    def _service_token(self) -> str:
        with self._lock:
            if self._token and self._token_expires - TOKEN_MARGIN > self._clock():
                return self._token
            form = {"grant_type": "client_credentials", "client_id": self._client_id, "client_secret": self._secret}
            try:
                reply = self._http.post(f"{self._issuer}/protocol/openid-connect/token", form)
            except OSError as exc:
                raise AuthError(
                    f"the sync account could not sign in: Keycloak did not answer ({exc.__class__.__name__})"
                ) from exc
            token = reply.body.get("access_token")
            if reply.status != 200 or not isinstance(token, str):
                error = reply.body.get("error") or f"HTTP {reply.status}"
                raise AuthError(f"the sync account could not sign in: {error} (check KG_SYNC_CLIENT_SECRET)")
            self._token = token
            self._token_expires = self._clock() + float(reply.body.get("expires_in", 60))
            return token
