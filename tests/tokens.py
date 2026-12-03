"""A made-up identity provider for tests: key pairs, a key set and signed access tokens shaped like Keycloak's."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from collections.abc import Mapping
from typing import Any

import jwt
from cryptography.hazmat.primitives.asymmetric import ec, rsa
from jwt.algorithms import ECAlgorithm, RSAAlgorithm

ISSUER = "http://127.0.0.1:18080/realms/kgpoc"
AUDIENCE = "kgpoc-api"
CLIENT = "kgpoc-cli"


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


class FakeIssuer:
    """Signs tokens with an RSA key (kid ``k1``) and, on request, an EC key (kid ``e1``)."""

    def __init__(self) -> None:
        """Make fresh keys."""
        self.rsa = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        self.ec = ec.generate_private_key(ec.SECP256R1())
        self.keys: dict[str, dict[str, Any]] = {}
        self.add_rsa("k1", self.rsa)
        ec_jwk = json.loads(ECAlgorithm.to_jwk(self.ec.public_key()))
        self.keys["e1"] = {**ec_jwk, "kid": "e1", "use": "sig", "alg": "ES256"}

    def add_rsa(self, kid: str, key: rsa.RSAPrivateKey) -> None:
        """Publish an RSA public key under ``kid``."""
        self.keys[kid] = {**json.loads(RSAAlgorithm.to_jwk(key.public_key())), "kid": kid, "use": "sig", "alg": "RS256"}

    def jwks(self) -> dict[str, Any]:
        """The published key set."""
        return {"keys": list(self.keys.values())}

    def key_for(self, kid: str) -> Mapping[str, Any] | None:
        """The ``SigningKeys`` port, answered from the published set."""
        return self.keys.get(kid)

    @staticmethod
    def claims(user: str = "santosh", groups: tuple[str, ...] = ("/procurement",), **extra: Any) -> dict[str, Any]:
        """Access-token claims for a user, valid for five minutes."""
        now = int(time.time())
        base: dict[str, Any] = {
            "iss": ISSUER,
            "aud": [AUDIENCE, "account"],
            "sub": f"id-{user}",
            "typ": "Bearer",
            "azp": CLIENT,
            "preferred_username": user,
            "groups": list(groups),
            "iat": now,
            "exp": now + 300,
            "sid": "s-1",
            "jti": "j-1",
        }
        base.update(extra)
        return {k: v for k, v in base.items() if v is not None}

    def token(
        self, claims: Mapping[str, Any] | None = None, *, kid: str = "k1", alg: str = "RS256", key: Any = None
    ) -> str:
        """Sign claims with the issuer's key (or ``key``)."""
        signer = key if key is not None else (self.ec if alg.startswith("ES") else self.rsa)
        return jwt.encode(dict(claims or self.claims()), signer, algorithm=alg, headers={"kid": kid})

    def unsigned(self, claims: Mapping[str, Any] | None = None, *, kid: str = "k1") -> str:
        """A token with ``alg: none`` and no signature."""
        header = _b64(json.dumps({"alg": "none", "typ": "JWT", "kid": kid}).encode())
        body = _b64(json.dumps(dict(claims or self.claims())).encode())
        return f"{header}.{body}."

    def hmac_with_public_key(self, claims: Mapping[str, Any] | None = None, *, kid: str = "k1") -> str:
        """The classic key-confusion attack: HS256 keyed with the issuer's public key."""
        from cryptography.hazmat.primitives import serialization

        public = self.rsa.public_key()
        secret = public.public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
        header = _b64(json.dumps({"alg": "HS256", "typ": "JWT", "kid": kid}).encode())
        body = _b64(json.dumps(dict(claims or self.claims())).encode())
        sig = _b64(hmac.new(secret, f"{header}.{body}".encode(), hashlib.sha256).digest())
        return f"{header}.{body}.{sig}"
