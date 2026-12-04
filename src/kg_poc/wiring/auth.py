"""Wiring of the sign-in layer: the token verifier, the login client and the credential store from the settings."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from kg_poc.adapters.auth.http import Http, UrllibHttp
from kg_poc.adapters.auth.jwks import Fetch, HttpSigningKeys
from kg_poc.adapters.auth.keycloak_admin import KeycloakMembership
from kg_poc.adapters.auth.keyring_store import KeyringTokenStore
from kg_poc.adapters.auth.oidc import OidcLogin
from kg_poc.auth.membership import CachedMembership, MembershipSource, TokenMembership
from kg_poc.auth.ports import TokenStore
from kg_poc.auth.principals import PrincipalMap
from kg_poc.auth.resolve import current_requester
from kg_poc.auth.session import SignIn
from kg_poc.auth.verify import JwtVerifier
from kg_poc.config import ConfigError, Settings
from kg_poc.docint.access import Requester


def issuer_http(settings: Settings) -> UrllibHttp:
    """The HTTP client for the issuer: it trusts KG_OIDC_CA_FILE when one is set (auth-prod's local CA)."""
    return UrllibHttp(ca_file=settings.oidc_ca_file or None)


@dataclass(frozen=True, slots=True)
class SignInKit:
    """The parts the command line and the API need."""

    login: OidcLogin
    verifier: JwtVerifier
    session: SignIn


def _fetch_with(http: Http) -> Fetch:
    """Read the key set through the same HTTP client as the login."""

    def fetch(url: str, _timeout: float) -> bytes:
        reply = http.get(url)
        if reply.status != 200:
            raise OSError(f"HTTP {reply.status}")
        return json.dumps(reply.body).encode()

    return fetch


def build_verifier(settings: Settings, login: OidcLogin, http: Http, *, clients: tuple[str, ...] = ()) -> JwtVerifier:
    """A verifier for the realm's tokens, with its key set read from the issuer's discovery document."""
    keys = HttpSigningKeys(lambda: login.endpoint("jwks_uri"), fetch=_fetch_with(http))
    return JwtVerifier(keys, issuer=settings.oidc_issuer, audience=settings.oidc_audience, clients=clients)


def build_sign_in(settings: Settings, *, http: Http | None = None, store: TokenStore | None = None) -> SignInKit:
    """The command line's sign-in: device or browser login, tokens in the system credential store."""
    client = http or issuer_http(settings)
    login = OidcLogin(settings.oidc_issuer, settings.oidc_client, http=client)
    verifier = build_verifier(settings, login, client, clients=(settings.oidc_client,))
    tokens = store or KeyringTokenStore(settings.oidc_issuer, settings.oidc_client)
    return SignInKit(login=login, verifier=verifier, session=SignIn(login, tokens, verifier))


def principal_map(settings: Settings) -> PrincipalMap:
    """The group mapping: the file named by KG_PRINCIPAL_MAP, or a path maps to itself."""
    if not settings.principal_map:
        return PrincipalMap.by_group_path()
    try:
        return PrincipalMap.load(Path(settings.principal_map))
    except ValueError as exc:
        raise ConfigError(f"KG_PRINCIPAL_MAP: {exc}") from exc


def group_resolver(settings: Settings) -> Callable[[str], bool] | None:
    """Whether a source group is granted by some sign-in group: known only when a map file names the paths."""
    principals = principal_map(settings)
    if not principals.explicit:
        return None
    return lambda name: bool(principals.paths_for(name))


def membership_source(settings: Settings, http: Http | None = None) -> MembershipSource:
    """Token groups, or live groups from Keycloak with a short cache (KG_MEMBERSHIP)."""
    if settings.membership == "token":
        return TokenMembership()
    live = KeycloakMembership(
        settings.oidc_issuer, settings.sync_client, settings.sync_secret, http=http or issuer_http(settings)
    )
    return CachedMembership(live, settings.membership_ttl)


def signed_in_requester(
    settings: Settings, kit: SignInKit | None = None, membership: MembershipSource | None = None
) -> Requester:
    """The requester of the signed-in user: a checked access token, its current groups mapped to source groups."""
    kit = kit or build_sign_in(settings)
    return current_requester(kit.session.identity(), membership or membership_source(settings), principal_map(settings))


def build_api_verifier(settings: Settings, http: Http | None = None) -> JwtVerifier:
    """The API's verifier: the realm's tokens for the kgpoc-api audience, from any client of the realm."""
    client = http or issuer_http(settings)
    login = OidcLogin(settings.oidc_issuer, settings.oidc_client, http=client)
    return build_verifier(settings, login, client)
