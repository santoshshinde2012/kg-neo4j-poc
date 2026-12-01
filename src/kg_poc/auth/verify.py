"""Local validation of access tokens: signature, algorithm, issuer, audience, time and token type.

The checks follow RFC 8725 (JWT best current practice) and RFC 9068 (JWT access tokens). Nothing is trusted from the
token before its signature is checked with a key the identity provider published, and the algorithm comes from a
fixed allowlist, never from the token alone (so ``none`` and an HMAC signed with the public key are refused).
"""

from __future__ import annotations

import json
import time
from collections.abc import Collection, Mapping
from typing import Any

import jwt
from jwt.exceptions import InvalidAudienceError, InvalidIssuerError, InvalidSignatureError, PyJWTError

from kg_poc.auth.model import Identity, TokenRejectedError
from kg_poc.auth.ports import Clock, SigningKeys

DEFAULT_ALGORITHMS = ("RS256", "PS256", "ES256", "EdDSA")
DEFAULT_LEEWAY = 30  # seconds of clock skew allowed on exp, nbf and iat
MAX_TOKEN_CHARS = 16_384
ACCESS_TOKEN_TYPE = "Bearer"  # noqa: S105 - a token type, not a secret. Keycloak's ``typ`` for access tokens; ID and refresh tokens say otherwise
_KEY_TYPES = {"RS": "RSA", "PS": "RSA", "ES": "EC", "Ed": "OKP"}


class JwtVerifier:
    """Validates a JWT access token against the issuer's published keys."""

    def __init__(
        self,
        keys: SigningKeys,
        *,
        issuer: str,
        audience: str,
        clients: Collection[str] = (),
        algorithms: Collection[str] = DEFAULT_ALGORITHMS,
        leeway: int = DEFAULT_LEEWAY,
        clock: Clock = time.time,
    ) -> None:
        """Create the verifier. ``clients`` limits ``azp``; empty allows any client of the issuer."""
        if not issuer or not audience:
            raise ValueError("the issuer and the audience must be set")
        if leeway < 0:
            raise ValueError("the leeway must not be negative")
        unsafe = sorted(a for a in algorithms if a == "none" or a.startswith("HS"))
        if unsafe:
            raise ValueError(f"these algorithms are never accepted for access tokens: {unsafe}")
        self._keys = keys
        self._issuer = issuer
        self._audience = audience
        self._clients = frozenset(clients)
        self._algorithms = frozenset(algorithms)
        self._leeway = leeway
        self._clock = clock

    def verify(self, token: str) -> Identity:
        """Return the identity the token proves, or raise ``TokenRejectedError``."""
        if not token or len(token) > MAX_TOKEN_CHARS or token.count(".") != 2:
            raise TokenRejectedError("malformed")
        header = self._header(token)
        alg = str(header.get("alg", ""))
        if alg not in self._algorithms:
            raise TokenRejectedError("algorithm not allowed", alg or "missing")
        kid = header.get("kid")
        if not isinstance(kid, str) or not kid:
            raise TokenRejectedError("unknown signing key", "no key id")
        jwk = self._keys.key_for(kid)
        if jwk is None:
            raise TokenRejectedError("unknown signing key")
        if jwk.get("alg") not in (None, alg) or jwk.get("kty") != _KEY_TYPES.get(alg[:2]):
            raise TokenRejectedError("algorithm not allowed", "the key is for another algorithm")
        claims = self._decode(token, jwk, alg)
        self._check_time(claims)
        return self._identity(claims)

    @staticmethod
    def _header(token: str) -> dict[str, Any]:
        try:
            header = jwt.get_unverified_header(token)
        except PyJWTError as exc:
            raise TokenRejectedError("malformed") from exc
        return header

    def _decode(self, token: str, jwk: Mapping[str, Any], alg: str) -> dict[str, Any]:
        try:
            key = jwt.PyJWK(dict(jwk), algorithm=alg).key
            claims: dict[str, Any] = jwt.decode(
                token,
                key=key,
                algorithms=[alg],
                audience=self._audience,
                issuer=self._issuer,
                options={
                    "require": ["exp", "iat", "iss", "aud", "sub"],
                    "verify_exp": False,
                    "verify_nbf": False,
                    "verify_iat": False,
                },
            )
        except InvalidSignatureError as exc:
            raise TokenRejectedError("bad signature") from exc
        except InvalidIssuerError as exc:
            raise TokenRejectedError("wrong issuer") from exc
        except InvalidAudienceError as exc:
            raise TokenRejectedError("wrong audience") from exc
        except jwt.MissingRequiredClaimError as exc:
            raise TokenRejectedError("missing claim", exc.claim) from exc
        except (PyJWTError, ValueError, TypeError, json.JSONDecodeError) as exc:
            raise TokenRejectedError("malformed") from exc
        return claims

    def _check_time(self, claims: Mapping[str, Any]) -> None:
        now = self._clock()
        try:
            exp, iat = float(claims["exp"]), float(claims["iat"])
            nbf = float(claims.get("nbf", iat))
        except (TypeError, ValueError) as exc:
            raise TokenRejectedError("malformed", "a time claim is not a number") from exc
        if now > exp + self._leeway:
            raise TokenRejectedError("expired")
        if now + self._leeway < iat:
            raise TokenRejectedError("issued in the future")
        if now + self._leeway < nbf:
            raise TokenRejectedError("not yet valid")

    def _identity(self, claims: Mapping[str, Any]) -> Identity:
        if claims.get("typ", ACCESS_TOKEN_TYPE) != ACCESS_TOKEN_TYPE:
            raise TokenRejectedError("wrong token type", str(claims.get("typ")))
        client = str(claims.get("azp", ""))
        if self._clients and client not in self._clients:
            raise TokenRejectedError("wrong client", client or "missing")
        username = claims.get("preferred_username")
        subject = claims.get("sub")
        if not isinstance(username, str) or not username.strip():
            raise TokenRejectedError("missing claim", "preferred_username")
        if not isinstance(subject, str) or not subject:
            raise TokenRejectedError("missing claim", "sub")
        raw_groups = claims.get("groups", [])
        if not isinstance(raw_groups, list) or not all(isinstance(g, str) for g in raw_groups):
            raise TokenRejectedError("malformed", "groups is not a list of names")
        return Identity(
            subject=subject,
            username=username.strip(),
            groups=frozenset(g for g in raw_groups if g),
            issuer=str(claims["iss"]),
            client=client,
            session=str(claims.get("sid", "")),
            token_id=str(claims.get("jti", "")),
            expires_at=int(float(claims["exp"])),
        )
