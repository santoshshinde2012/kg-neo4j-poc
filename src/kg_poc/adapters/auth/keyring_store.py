"""Tokens in the operating system's credential store (the macOS Keychain), never in a file or the environment."""

from __future__ import annotations

import json

import keyring
import keyring.backend
import keyring.errors

from kg_poc.auth.model import AuthError, Tokens

SERVICE = "kgpoc"
INSECURE_BACKENDS = ("fail", "null", "PlaintextKeyring", "EncryptedKeyring")


def _secure(backend: keyring.backend.KeyringBackend) -> keyring.backend.KeyringBackend:
    cls = type(backend)
    name = f"{cls.__module__}.{cls.__name__}"
    if any(bad in name for bad in INSECURE_BACKENDS):
        raise AuthError(
            f"no secure credential store is available ({name}); the sign-in tokens are kept only in the "
            "operating system's store (the macOS Keychain, or Secret Service on Linux)"
        )
    return backend


class KeyringTokenStore:
    """The ``TokenStore`` port on ``keyring``. One entry per issuer and client."""

    def __init__(self, issuer: str, client_id: str, backend: keyring.backend.KeyringBackend | None = None) -> None:
        """Create the store; the backend defaults to the system's, and an insecure one is refused."""
        self._backend = backend
        self._account = f"{issuer.rstrip('/')}#{client_id}"

    def _ring(self) -> keyring.backend.KeyringBackend:
        return _secure(self._backend or keyring.get_keyring())

    def load(self) -> Tokens | None:
        """Return the stored tokens; a damaged entry is removed and reads as None."""
        try:
            raw = self._ring().get_password(SERVICE, self._account)
        except keyring.errors.KeyringError as exc:
            raise AuthError(f"the credential store could not be read: {exc.__class__.__name__}") from exc
        if raw is None:
            return None
        try:
            tokens = Tokens.from_json(json.loads(raw))
        except ValueError:
            tokens = None
        if tokens is None:
            self.clear()
        return tokens

    def save(self, tokens: Tokens) -> None:
        """Store the tokens."""
        try:
            self._ring().set_password(SERVICE, self._account, json.dumps(tokens.to_json()))
        except keyring.errors.KeyringError as exc:
            raise AuthError(f"the credential store could not be written: {exc.__class__.__name__}") from exc

    def clear(self) -> None:
        """Delete the entry when there is one."""
        try:
            self._ring().delete_password(SERVICE, self._account)
        except keyring.errors.PasswordDeleteError:
            pass
        except keyring.errors.KeyringError as exc:
            raise AuthError(f"the credential store could not be changed: {exc.__class__.__name__}") from exc
