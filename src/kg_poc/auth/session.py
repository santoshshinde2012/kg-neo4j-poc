"""The signed-in session of the command line: log in, hand out a fresh access token, log out."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from typing import Literal

from kg_poc.auth.model import AuthError, DevicePrompt, Identity, LoginError, SignInRequiredError
from kg_poc.auth.ports import Clock, LoginFlow, TokenStore, TokenVerifier

log = logging.getLogger(__name__)

LoginMethod = Literal["device", "browser"]
REFRESH_MARGIN = 30  # seconds: an access token closer than this to its expiry is refreshed first
LOGIN_HINT = "sign in with ./run.sh auth login (or uv run kgpoc auth login)"


class SignIn:
    """Logs in through the identity provider and keeps the tokens in the credential store."""

    def __init__(
        self,
        flow: LoginFlow,
        store: TokenStore,
        verifier: TokenVerifier,
        *,
        clock: Clock = time.time,
        refresh_margin: float = REFRESH_MARGIN,
    ) -> None:
        """Create the session from its ports."""
        self._flow = flow
        self._store = store
        self._verifier = verifier
        self._clock = clock
        self._margin = refresh_margin

    def login(
        self,
        method: LoginMethod,
        *,
        show_device: Callable[[DevicePrompt], None],
        show_url: Callable[[str], None],
    ) -> Identity:
        """Log in, check the new access token like any other, then store the tokens."""
        tokens = self._flow.device(show_device) if method == "device" else self._flow.browser(show_url)
        identity = self._verifier.verify(tokens.access_token)
        self._store.save(tokens)
        return identity

    def access_token(self) -> str:
        """A current access token, refreshed when it is about to expire, or ``SignInRequiredError``."""
        tokens = self._store.load()
        if tokens is None:
            raise SignInRequiredError(f"not signed in; {LOGIN_HINT}")
        now = self._clock()
        if tokens.expires_at - self._margin > now:
            return tokens.access_token
        if not tokens.refresh_token or (tokens.refresh_expires_at and tokens.refresh_expires_at <= now):
            self._store.clear()
            raise SignInRequiredError(f"the sign-in session has ended; {LOGIN_HINT}")
        try:
            fresh = self._flow.refresh(tokens.refresh_token)
        except LoginError as exc:
            self._store.clear()
            raise SignInRequiredError(f"the sign-in session has ended ({exc}); {LOGIN_HINT}") from exc
        self._store.save(fresh)
        return fresh.access_token

    def identity(self) -> Identity:
        """Who the stored sign-in says the user is, checked like a token from anyone else."""
        return self._verifier.verify(self.access_token())

    def logout(self) -> bool:
        """End the session at the provider (best effort) and forget the tokens. True when there was a sign-in."""
        tokens = self._store.load()
        if tokens is None:
            return False
        if tokens.refresh_token:
            try:
                self._flow.revoke(tokens.refresh_token)
            except AuthError as exc:
                log.warning("could not end the session at the identity provider: %s", exc)
        self._store.clear()
        return True
