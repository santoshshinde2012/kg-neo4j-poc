# Sign-in with Keycloak

Access control already decides, on every question, which documents a requester may read. This page is about the
other half: proving who the requester is. Keycloak signs people in, holds the users and groups, and issues tokens that
the command line and the API check before any question reaches the corpus. Back to the [docs index](README.md).

## Run Keycloak with Docker Compose

Keycloak is a set of services in `docker-compose.yml`, chosen by Compose profiles. `./run.sh up` still starts only
Neo4j; Keycloak starts when you ask for it.

| Profile | Services | What it is for |
|---|---|---|
| `auth-dev` | `keycloak-dev` | development mode, data in the `keycloak-dev-data` volume. The default (`KG_AUTH_PROFILE=dev`) |
| `auth-prod` | `keycloak-db` (PostgreSQL), `keycloak-prod` | production mode on PostgreSQL; Keycloak starts only after the database is healthy (`depends_on` with `service_healthy`) |
| `auth-test` | `keycloak-test` | a throwaway server for `./run.sh integration`, run under its own compose project (`<project>-authtest`) and port (`KEYCLOAK_TEST_PORT`), in memory, removed after the run |

Every Keycloak container is pinned by image digest, publishes its port on 127.0.0.1 only, has a health check on the
management port (`/health/ready`), memory, CPU and process limits, and `no-new-privileges`.

```bash
./run.sh auth init      # create .env from .env.example if needed, fill each empty secret with a random value
./run.sh auth up        # start Keycloak (KG_AUTH_PROFILE=prod for the PostgreSQL setup) and wait for the realm
./run.sh auth status    # container health and the issuer URL
./run.sh auth down      # stop it, keep its data
./run.sh auth reset     # delete its data; the realm is imported again on the next up
```

The secrets (`KEYCLOAK_ADMIN_PASSWORD`, `KG_SYNC_CLIENT_SECRET`, `KEYCLOAK_DB_PASSWORD`) live only in `.env`, which is
gitignored and kept at mode 600, or in your shell. `./run.sh auth init` never prints them. `./run.sh reset` deletes the
Neo4j demo volume only; Keycloak data is kept until `./run.sh auth reset`.

## The realm

`deploy/keycloak/kgpoc-realm.json` is imported when the server starts for the first time (an existing realm is never
overwritten). It holds:

- the groups `/procurement`, `/legal`, `/risk` and `/finance` with its child `/finance/ap`;
- four demo users: `priya` (`/procurement`), `leo` (`/legal`), `ravi` (`/risk`) and `dana` (`/finance/ap`). Their
  passwords in the file are made-up demo values for this local realm only;
- the public client `kgpoc-cli`: the device code grant and the authorization code flow with PKCE (S256 required) on a
  `http://127.0.0.1` loopback redirect. The password grant is off. Its tokens carry a `groups` claim with full group
  paths and the audience `kgpoc-api`;
- the confidential client `kgpoc-sync`: a service account with the single role `view-users` of `realm-management`
  and the `kc-admin-api` scope that the Admin REST API requires. It can read a user and the user's groups and change
  nothing (the integration tests prove both);
- token and session limits: access tokens live 300 seconds, refresh tokens rotate and cannot be reused, brute-force
  protection is on, passwords need at least 12 characters, and admin events are recorded.

## Limits

- The realm is a local demo: no email, no identity brokering and no LDAP. A real deployment points Keycloak at its
  directory (LDAP or Active Directory federation, or a SCIM feed) and keeps the same group paths.
- The `auth-prod` profile serves plain HTTP on 127.0.0.1. Anything shared needs TLS in front of it (a proxy, with Keycloak's
  proxy-headers option set for that proxy) and a hostname other than 127.0.0.1.
