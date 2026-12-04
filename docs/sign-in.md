# Sign-in with Keycloak

Access control already decides, on every question, which documents a requester may read. This page is about the
other half: proving who the requester is. Keycloak signs people in, holds the users and groups, and issues tokens that
the command line and the API check before any question reaches the corpus. Back to the [docs index](README.md).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/keycloak-map-dark.svg">
    <img src="images/keycloak-map-light.svg" alt="The sign-in use case as a map: Santosh, Ravi, Leo and Dana ask the same question, Keycloak turns their groups into token claims, a token check lets them onto the knowledge graph, and each route only enters the documents its groups may read, so Santosh and Ravi get a cited answer while Leo and Dana get the same refusal as missing data; a caller with no valid token is turned back with HTTP 401." width="900">
  </picture>
</p>

The same question, four people. Keycloak holds the users and their groups (`/procurement`, `/risk`, `/legal`,
`/finance/ap`) and puts the group paths in the token. The token check accepts only a token signed by the realm, for
the right audience and not expired; anything else is refused with HTTP 401 before a document is read. Each document
keeps the access rules its source gave it, so a route enters only the documents its groups may read. Santosh and Ravi
reach the Risk register and get a cited answer. Leo and Dana get the same reply a missing document gets, so a refusal
never hints that something exists. `./run.sh docs acl-refresh` applies a rights change at the source (here, Legal
added to the Risk register), and a group removed in Keycloak applies at the next token or, with `KG_MEMBERSHIP=live`,
on the next question.

## Run Keycloak with Docker Compose

Keycloak is a set of services in `docker-compose.yml`, chosen by Compose profiles. `./run.sh up` still starts only
Neo4j; Keycloak starts when you ask for it.

| Profile | Services | What it is for |
|---|---|---|
| `auth-dev` | `keycloak-dev` | development mode over plain HTTP on 127.0.0.1, for development on this machine only; data in the `keycloak-dev-data` volume. The default (`KG_AUTH_PROFILE=dev`) |
| `auth-prod` | `keycloak-db` (PostgreSQL), `keycloak-prod` | production mode on PostgreSQL, HTTPS only, with a certificate from a local CA; Keycloak starts only after the database is healthy (`depends_on` with `service_healthy`) |
| `auth-test` | `keycloak-test` | a throwaway server for `./run.sh integration`, run under its own compose project (`<project>-authtest`) and port (`KEYCLOAK_TEST_PORT`), in memory, removed after the run |

`./run.sh integration` also starts a throwaway copy of the `auth-prod` profile under its own compose project
(`<project>-authprodtest`) on `KEYCLOAK_PROD_TEST_PORT`, with random secrets, and removes it with its volumes after the
run, with its own throwaway CA. `tests/integration/test_keycloak_prod.py` checks realm discovery over HTTPS in
production mode, that the certificate is trusted only through the CA bundle, that plain HTTP gets no answer, a real
token through every check, live membership through the sync account, and that the database is healthy and publishes no
port. The demo
project's `keycloak-prod`, `keycloak-db` and `keycloak-db-data` are never touched by it.

Every Keycloak container is pinned by image digest, publishes its port on 127.0.0.1 only, has a health check on the
management port (`/health/ready`), memory, CPU and process limits, and `no-new-privileges`.

```bash
./run.sh auth init      # fill each empty secret in .env with a random value, and make the auth-prod certificate
./run.sh auth up        # start Keycloak (KG_AUTH_PROFILE=prod for the PostgreSQL and HTTPS setup) and wait for the realm
./run.sh auth status    # container health and the issuer URL
./run.sh auth down      # stop it, keep its data
./run.sh auth reset     # delete its data; the realm is imported again on the next up
```

The secrets (`KEYCLOAK_ADMIN_PASSWORD`, `KG_SYNC_CLIENT_SECRET`, `KEYCLOAK_DB_PASSWORD`) live only in `.env`, which is
gitignored and kept at mode 600, or in your shell. `./run.sh auth init` never prints them. `./run.sh reset` deletes the
Neo4j demo volume only; Keycloak data is kept until `./run.sh auth reset`.

### HTTPS for auth-prod

`./run.sh auth init` also writes a local certificate authority and a certificate for `127.0.0.1` and `localhost` to
`.state/keycloak-tls` (`ca.crt`, `server.crt`, `server.key`; ignored by git, valid 90 days). The `auth-prod` profile
mounts that folder read-only and serves HTTPS only (`KC_HTTP_ENABLED=false`); the health check uses the management port
inside the container. With `KG_AUTH_PROFILE=prod`, `run.sh` sets:

| Setting | Value |
|---|---|
| `KG_OIDC_ISSUER` | `https://127.0.0.1:<KEYCLOAK_PORT>/realms/kgpoc` |
| `KG_OIDC_CA_FILE` | `.state/keycloak-tls/ca.crt` |

Every call the app makes to Keycloak (discovery, logins, the key set, live membership) checks the server certificate and
the host name against that CA bundle. Only the CA is trusted for it; the system trust store is not used when a bundle is
set. `./run.sh auth up` refuses to start `auth-prod` without the certificate. To make a new one (for example after 90
days), delete `.state/keycloak-tls`, run `./run.sh auth init` again and restart with `./run.sh auth down` and
`./run.sh auth up`. Sign in again afterward: tokens are stored per issuer, so the https issuer has its own.

```bash
export KG_AUTH_PROFILE=prod
./run.sh auth init
./run.sh auth up        # Keycloak (prod) is up: issuer https://127.0.0.1:18080/realms/kgpoc
./run.sh auth login
```

`auth-dev` stays on plain HTTP and is for development on this machine only. It listens on 127.0.0.1, and the app accepts
an http issuer only on a loopback address.

## The realm

`deploy/keycloak/kgpoc-realm.json` is imported when the server starts for the first time (an existing realm is never
overwritten). It holds:

- the groups `/procurement`, `/legal`, `/risk` and `/finance` with its child `/finance/ap`;
- four demo users: `santosh` (`/procurement`), `leo` (`/legal`), `ravi` (`/risk`) and `dana` (`/finance/ap`). Their
  passwords are made-up demo values for this local realm only, in each user's `credentials` in that file;
- the public client `kgpoc-cli`: the device code grant and the authorization code flow with PKCE (S256 required) on a
  `http://127.0.0.1` loopback redirect. The password grant is off. Its tokens carry a `groups` claim with full group
  paths and the audience `kgpoc-api`;
- the confidential client `kgpoc-sync`: a service account with the single role `view-users` of `realm-management`
  and the `kc-admin-api` scope that the Admin REST API requires. It can read a user and the user's groups and change
  nothing (the integration tests prove both);
- token and session limits: access tokens live 300 seconds, refresh tokens rotate and cannot be reused, brute-force
  protection is on, passwords need at least 12 characters, and admin events are recorded.

## Sign in from the command line

```bash
./run.sh auth login            # device code: open the page it prints, check the code, approve
./run.sh auth login --browser  # or: this machine's browser, PKCE with a 127.0.0.1 redirect on a free port
./run.sh auth whoami           # the user and the group paths, read from a checked access token
./run.sh auth logout           # end the session at Keycloak and forget the tokens
```

With the default `KG_AUTH=auto`, a stated `--user` or `KG_USER` wins over the sign-in. If you exported `KG_USER` and
`KG_GROUPS` for the stated examples, run `unset KG_USER KG_GROUPS` before asking as the signed-in user.

Both logins use PKCE (S256), which the realm requires, and neither sends a password to this program. The browser
login also checks `state`, and the `iss` of the redirect against the issuer (RFC 9207), so an answer from another
identity provider is refused. The tokens are
kept in the system credential store (the macOS Keychain, service `kgpoc`), never in `.env`, a file or the environment;
a plaintext or missing credential store is refused. An access token lives five minutes and is renewed from the refresh
token when it is within 30 seconds of expiry. The refresh token rotates on every use, so a copied one stops working.
When the session ends (sign-out, idle for 30 minutes, an administrator ending it, or the user disabled), the next
command says to sign in again and removes the stored tokens.

## Who is asking

Every command that reads the corpus asks as one requester: a user and the source groups the user is in.

| `KG_AUTH` | The requester | Audit label |
|---|---|---|
| `auto` (default) | `--user` and `--group` (or `KG_USER`, `KG_GROUPS`) when given; otherwise the signed-in user | `stated` or `token` |
| `oidc` | the signed-in user only; a stated name is refused | `token` |
| `stated` | a stated name only (offline and development use, no Keycloak needed) | `stated` |

A signed-in requester comes from a checked access token: the user is `preferred_username`, and the groups are the
token's group paths mapped exactly to source group names. By default `/procurement` is `group:procurement` and
`/finance/ap` is `group:finance/ap`. There is no inheritance: `/finance/ap` does not grant `group:finance`, so `dana`
does not see a document labeled only `group:finance`. To map names that differ, set `KG_PRINCIPAL_MAP` to a JSON file
such as `{"groups": {"finance": ["/finance", "/finance/ap"]}}`; then a path it does not name is ignored and logged.

The audit trail keeps who asked (`caller`: the signed-in account with its id, client and session, or the local account
for a stated name), the user the question was asked as (`actor`), how that was established (`basis`), the groups the
rules were matched against (`groups`), where a signed-in user's groups came from (`membership`: `token` or `live`),
and, for every item withheld, its id. A stated name is never proof: anyone at the keyboard can type one. Use `KG_AUTH=oidc` wherever that
matters.

## The HTTP API

```bash
./run.sh api      # http://127.0.0.1:18000 (needs Neo4j and Keycloak up)
```

| Route | Body | Answer |
|---|---|---|
| `GET /healthz` | none, no token | `{"status": "ok"}` |
| `GET /metrics` | none, no token | request counts and durations per route template and status, and answers per rung, in the Prometheus text format. No user, token, question or raw path is ever a label |
| `GET /v1/whoami` | none | the user, the mapped groups, who asked and the basis (`token`) |
| `POST /v1/ask` | `{"question": "...", "as_of": "YYYY-MM-DD"}` | the answer as JSON, from the documents this user may read |
| `POST /v1/search` | `{"query": "...", "mode": "rerank", "limit": 5}` | the hits this user may see |

Every request needs `Authorization: Bearer <access token>` for the `kgpoc-api` audience. The token is checked locally
on every request (as described below) and the requester is built again each time, so nothing one user saw can reach
another request. A refused token gets 401 with a `WWW-Authenticate: Bearer` header naming the reason. Other limits:
429 over `KG_API_RATE` per user or 30 failed tokens per minute per address, 413 over `KG_API_MAX_BODY`, 422 for a
malformed body, 504 after `KG_API_TIMEOUT`, 403 for a disabled account, and 503 when the keys or the live
membership cannot be read (never a fallback). There is no OpenAPI page, and responses carry `Cache-Control: no-store`, `X-Content-Type-Options: nosniff`,
`Referrer-Policy: no-referrer`, a `Content-Security-Policy` that lets nothing load or frame them, and over HTTPS
`Strict-Transport-Security`. On Ctrl-C or SIGTERM the server finishes requests in flight for up to 10 seconds, then
stops and closes the database driver.

Every response, a refusal included, carries an `X-Request-ID` header. A caller may send its own id (up to 64 letters,
digits, `.`, `_` or `-`); anything else is replaced by a new random id. With `KG_LOG_LEVEL=INFO` the API logs one
access line per request (method, path, status and duration in milliseconds, never the token, the body or the
question), and with `KG_LOG_FORMAT=json` every line logged while serving a request carries its `request_id`, so a
caller's report can be joined to the server log.

The API listens on 127.0.0.1. To serve other machines, put TLS in front of it and use an https issuer.

## When a user's groups change

| `KG_MEMBERSHIP` | A user removed from a group, or disabled, loses access | Cost |
|---|---|---|
| `token` (default) | when the access token expires (at most 300 seconds) or the session ends | none: the token is checked locally |
| `live` | within `KG_MEMBERSHIP_TTL` seconds (default 30) | one admin API read per user per TTL, by `kgpoc-sync` |

In `live` mode the groups come from Keycloak, not from the token, and a disabled or deleted account is refused. If
Keycloak cannot be read, the question is refused rather than answered from old groups. An administrator can also end
a user's sessions in Keycloak, which stops refresh at once; the current access token still works until it expires
unless `live` mode is on.

## When the source's rights change

Rights stay on the document: each stored document keeps the access rules its source states, and every question
builds its scope from them. When the source changes (a group added to a contract, or removed), apply it without
re-reading any text:

```bash
./run.sh docs acl-refresh --dry-run   # what would change
./run.sh docs acl-refresh --check     # the same, and exit status 1 when the stored rules differ from the source
./run.sh docs acl-refresh             # apply; each change is audited as acl_change with the rules before and after
```

The next question, from any user, uses the new rules. Stored documents the folder no longer has are reported and left
as they are (`docs reingest --prune` removes them). With `KG_PRINCIPAL_MAP` set, a rule naming a group that no
sign-in group grants is reported as a warning, since nobody could be given that access by signing in. `docs ingest`
gives the same warning at intake and records the rules in the `ingest` audit event (`unresolved`). Such a document
stays closed to that group: an unmapped principal is denied, never guessed. To run the refresh on a schedule, see
[operations](operations.md#running-the-document-corpus-week-by-week).

## How a token is checked

Every access token is checked on this machine before anything is read (`src/kg_poc/auth/verify.py`, following RFC 8725
and RFC 9068). A token is refused, with a short reason and never with the token text, when:

| Check | Refused as |
|---|---|
| The header algorithm is not RS256, PS256, ES256 or EdDSA (`none` and every HMAC algorithm are never accepted, so an HMAC signed with the public key fails) | `algorithm not allowed` |
| The key id is missing or not in the key set, even after one refresh | `unknown signing key` |
| The signature does not match the published key, or the payload was changed | `bad signature` |
| `iss` is not the realm, or `aud` does not contain `kgpoc-api` | `wrong issuer`, `wrong audience` |
| `exp` has passed, or `nbf` or `iat` is in the future, beyond 30 seconds of clock skew | `expired`, `not yet valid`, `issued in the future` |
| `typ` is not `Bearer` (an ID token or a refresh token) or `azp` is not an allowed client | `wrong token type`, `wrong client` |
| `sub`, `preferred_username`, `exp`, `iat`, `iss` or `aud` is missing | `missing claim` |
| The request has no `Authorization: Bearer` header (the API's challenge then carries no error code) | `no token` |

The key set comes from the realm's JWKS endpoint over https, or http on 127.0.0.1 only. It is cached for five minutes.
A token with an unknown key id (the realm rotated its keys) triggers one refresh, at most once every 30 seconds, so
made-up key ids cannot flood Keycloak. If Keycloak is unreachable, keys that are still fresh keep working; with no keys
at all, every token is refused.

## Limits

- The realm is a local demo: no email, no identity brokering and no LDAP. A real deployment points Keycloak at its
  directory (LDAP or Active Directory federation, or a SCIM feed) and keeps the same group paths.
- The `auth-prod` profile serves HTTPS on 127.0.0.1 with a certificate from a local CA. It runs Keycloak's production
  mode (`start`, strict hostname, PostgreSQL, HTTPS only), but it is not a hardened deployment: the CA is a local one
  made on this machine, the hostname is 127.0.0.1, there is one node and one database with no backups. Anything shared
  needs a certificate from the team's CA for a real hostname (in Keycloak or in a proxy with Keycloak's proxy-headers
  option set for it). The integration tests prove the profile starts over HTTPS, refuses plain HTTP and issues tokens
  that pass every check.
- `auth-dev` is plain HTTP and for development on this machine only.
