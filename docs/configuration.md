# Configuration reference

Every setting the proof of concept reads, in one place. Settings come from the environment, then `.env` (plain
`KEY=value` lines, no quotes), then the built-in default. A variable already exported in your shell wins over `.env`.
[`.env.example`](../.env.example) has the same list as comments, and the [project reference](reference.md#configuration) has a short table. A test checks that
this page names every variable the code reads.

Bad values fail early. `run.sh` checks the project name, ports, password length and stray quotes before it starts
Docker, and the command line prints every problem in one message and exits with status 2.

## Database connection

| Variable | Default | Accepted values and effect |
|---|---|---|
| `NEO4J_URI` | `bolt://localhost:17687` | where the CLI connects. A non-local address without `bolt+s://` or `neo4j+s://` logs a warning |
| `NEO4J_USER` | `neo4j` | login name |
| `NEO4J_APP_USER` | `kgpoc_app` | the Neo4j account of the answering commands (`ask`, `docs ask`, `docs search`, `api`); `./run.sh up` creates or replaces it. Letters, digits and `_` |
| `NEO4J_APP_PASSWORD` | empty | its password. Empty: `./run.sh up` makes a random one in `.state/neo4j-app-password` (mode 600) |
| `KG_NEO4J_READ_ONLY` | empty | `1`: every Neo4j query runs in read access mode and writes are refused. `run.sh` sets it for the answering commands |
| `NEO4J_PASSWORD` | `kgpoc-local-only` | at least 8 characters. The development default is accepted only for a Neo4j on this machine. For anything shared, set it in the environment, not in a file |
| `NEO4J_DATABASE` | `neo4j` | database name the CLI uses |
| `NEO4J_CONNECT_TIMEOUT` | `10` | seconds to open one connection; must be above 0 |
| `NEO4J_CONNECT_RETRIES` | `3` | start-up attempts with backoff while the server is still starting; at least 1 |
| `NEO4J_RETRY_SECONDS` | `15` | seconds a transaction is retried after a transient error |
| `NEO4J_CA_FILE` | empty | a CA certificate (PEM). Bolt is then encrypted and the server certificate checked against it; needs a `bolt://` or `neo4j://` URI. See [operations](operations.md#tls-for-bolt-and-the-api-optional) |

## Stores and folders

| Variable | Default | Accepted values and effect |
|---|---|---|
| `KG_BACKEND` | `neo4j` | `neo4j`, or `memory` (state lives for one command; use `./run.sh offline-demo`) |
| `KG_PASSAGE_STORE` | `neo4j-fulltext` | `neo4j-fulltext`, `file-keyword`, `file-vector` (hashing embedder), `memory-keyword`, `memory-vector`. The two `memory-*` stores need `KG_BACKEND=memory`; `neo4j-fulltext` needs `KG_BACKEND=neo4j` |
| `KG_STATE_DIR` | `.state/` | where the file passage stores write one JSON file per release, and where the audit trail, gap log, last good answers and extraction cache are kept |
| `KG_DATA_DIR` | `data/` | folder that holds `datasets/v1`, `datasets/v2` and the document corpus |

## Logging

| Variable | Default | Accepted values and effect |
|---|---|---|
| `KG_LOG_LEVEL` | `WARNING` | `DEBUG`, `INFO`, `WARNING`, `ERROR`. The command line also takes `--log-level` |
| `KG_LOG_FORMAT` | `text` | `text`, or `json` (one JSON object per line). Logs go to stderr; answers and tables stay on stdout |

## Document layer

| Variable | Default | Accepted values and effect |
|---|---|---|
| `KG_READ_GUARD` | `process` | `process` reads each file in a child process with a time and CPU limit, so one bad file fails alone. `direct` reads in this process |
| `KG_OCR` | `auto` | `auto` picks Apple Vision on a Mac, else Tesseract, else none. Or name `tesseract`, `apple-vision` or `none` |
| `KG_VISION_MODEL` | empty | an Ollama vision model that reads charts in pictures. Empty means off |
| `KG_PAGE_VLM` | empty | an Ollama vision-language model (for example `qwen2.5vl:3b`) that reads scanned pages and pictures, each line checked against the OCR engine, which is also the fallback. Empty means OCR alone. See [document types](document-types.md) |
| `KG_OLLAMA_URL` | `http://localhost:11434` | where Ollama listens. Must be an http or https address with a host name |
| `KG_OLLAMA_TIMEOUT` | `180` | seconds one model call may take before it counts as failed; must be above 0 |
| `KG_OLLAMA_RETRIES` | `2` | tries after the first for a failure that may pass: no connection, a timeout, HTTP 429 or 5xx, with the wait doubling from 1 second. A rejected request (4xx) is never repeated. 0 turns retries off |
| `KG_VECTOR_QUANTIZATION` | `binary` | the quantization of the Neo4j vector index: `binary` (rescored, the Neo4j default since 2026.09), `scalar` or `none`. `docs index` rebuilds the index when it differs; measure the effect with `docs vector-recall` |
| `KG_EMBED_MODEL` | empty | an Ollama embedding model for chunk search. Empty means the local embedding model when `KG_MODELS` allows it, else the hashing embedder |
| `KG_EXTRACT_MODEL` | empty | an Ollama model that extracts entities and relations. Empty means the rule extractor |
| `KG_ANSWER_MODEL` | empty | an Ollama model that writes answers. Every claim is still checked against the evidence. Empty means the extractive writer |
| `KG_OTEL` | `off` | OpenTelemetry traces and metrics for searches and model calls: `off`, `console` (printed to stderr) or `otlp` (spans over OTLP/HTTP to OTEL_EXPORTER_OTLP_ENDPOINT, needs the `observability` group). See [operations.md](operations.md#traces-and-metrics) |
| `KG_CONTEXT_MODEL` | empty | an Ollama model that writes a short context for every chunk at ingest (contextual retrieval), cached under `KG_STATE_DIR`. Empty means only the rule-written where-am-I line. See [search.md](search.md#model-written-chunk-context-optional) |
| `KG_JUDGE_MODEL` | empty | an Ollama model that judges faithfulness in `docs ask-eval` and `docs quality` (temperature 0, JSON reply), or `hhem` for the local HHEM-2.1-Open classifier (needs `uv sync --group models`). Empty means the deterministic lexical judge, which is also the fallback when a reply cannot be read |
| `KG_MALWARE_SCANNER` | `auto` | `auto` uses ClamAV only when a test scan succeeds, else the local signature check. `clamav` requires ClamAV and holds a file it cannot scan. `signature` keeps the local check only. `stub` scans nothing |
| `KG_SPEND_CAP` | empty | A limit in US dollars. `docs ingest` and `docs reingest` estimate their cost before they start (the pages they will read times the cost per 1,000 pages that earlier ingests measured, see `docs metrics`) and stop with exit status 3 when the estimate is over the limit. Empty means no cap. `0` stops every run with a measured cost. With no earlier ingest there is nothing to estimate from, so the first run goes ahead |
| `KG_COMMUNITIES` | `auto` | `auto` and `leiden` group communities with the Leiden algorithm of Neo4j Graph Data Science (memory backend: plain-Python Louvain). `louvain` forces the plain-Python method on Neo4j too |
| `KG_MODELS` | `auto` | `auto` uses the local models (embeddings, re-ranker, name detection) when they are installed and downloaded, and the offline fallbacks (hashing, word overlap, patterns only) otherwise, with one warning. `local` requires them and stops with the fix when they are missing. `offline` never loads them. `KG_EMBED_MODEL` (Ollama) still wins for embeddings when set |
| `KG_MODELS_DIR` | `.models/` | where `./run.sh models` puts the downloaded model files (about 190 MB). Kept when `./run.sh reset` deletes `.state/` |
| `KG_PII` | `on` | `on` masks personal data before any index sees the text. `off` keeps the text as read |

## Who is asking

| Variable | Default | Accepted values and effect |
|---|---|---|
| `KG_AUTH` | `auto` | where the requester comes from. `auto`: a stated `--user` or `KG_USER` when given, else the signed-in user (`./run.sh auth login`). `oidc`: the signed-in user only; a stated name is refused. `stated`: only a stated name (offline and development use). A stated name is not proven: it is labeled `stated` in the audit trail and a note says so on stderr |
| `KG_MEMBERSHIP` | `token` | how current a signed-in user's groups are. `token`: as the access token says, so a removal takes effect when the token expires (300 seconds in the demo realm) or the session ends. `live`: read the user's groups and enabled flag from Keycloak's admin API through the `kgpoc-sync` service account on each question (cached for `KG_MEMBERSHIP_TTL`); if Keycloak cannot be read, the question is refused |
| `KG_MEMBERSHIP_TTL` | `30` | seconds a live membership read is reused, 0 to 3600 |
| `KG_SYNC_CLIENT_ID` | `kgpoc-sync` | the service account that reads memberships for `KG_MEMBERSHIP=live` (its secret is `KG_SYNC_CLIENT_SECRET`) |
| `KG_API_TLS_CERT` / `KG_API_TLS_KEY` | empty | a server certificate and its key (PEM): `./run.sh api` then serves HTTPS. Set both or neither; `./run.sh tls-certs` makes local ones |
| `KG_API_HOST` / `KG_API_PORT` | `127.0.0.1` / `18000` | where `./run.sh api` listens. A host other than 127.0.0.1 needs an https `KG_OIDC_ISSUER` (and TLS in front of the API) |
| `KG_API_RATE` | `60` | requests per minute per signed-in user; failed tokens are limited to 30 per minute per client address |
| `KG_API_TIMEOUT` | `30` | seconds one question may take before the API answers 504 |
| `KG_API_MAX_BODY` | `16384` | the largest request body in bytes (at least 256); larger bodies get 413 |
| `KG_API_CONCURRENCY` | `2` | questions answered at the same time |
| `KG_PRINCIPAL_MAP` | empty | a JSON file `{"groups": {"<source group>": "/keycloak/path" or ["/path", ...]}}`. Empty: a group path maps to the same name without the leading slash (`/finance/ap` is `group:finance/ap`). With a file, only the paths it names count; others are ignored and logged. A parent group never includes its children |
| `KG_USER` | empty | the user a question is asked as, stated and unverified, for `docs ask`, `docs search`, `docs search-eval`, `docs ask-eval`, `docs quality`, `docs canary` and `docs compare`. `--user` wins over it. Without a user these commands stop with exit status 2 |
| `KG_GROUPS` | empty | the user's groups, a comma-separated list. One `--group` per group wins over it. A document is readable when its access rules name one of the groups, the user, or `public` ([protection](protection.md)) |

## Sign-in (Keycloak)

Keycloak runs from `docker-compose.yml` through profiles: `auth-dev` (development mode, data in a volume), `auth-prod` (production mode on PostgreSQL, started after the database is healthy) and `auth-test` (a throwaway server for the integration tests, under its own compose project). See [sign-in](sign-in.md).

| Variable | Default | Accepted values and effect |
|---|---|---|
| `KG_AUTH_PROFILE` | `dev` | `dev` or `prod`: which Keycloak setup `./run.sh auth up`, `down`, `status` and `logs` use |
| `KEYCLOAK_PORT` | `18080` | host port of Keycloak, bound to 127.0.0.1 |
| `KEYCLOAK_TEST_PORT` | `18081` | host port of the throwaway `keycloak-test`; must differ from `KEYCLOAK_PORT` |
| `KEYCLOAK_PROD_TEST_PORT` | `18082` | host port of the throwaway `auth-prod` copy that `./run.sh integration` starts; all three Keycloak ports must differ |
| `KEYCLOAK_ADMIN_USER` | `kgpoc-admin` | the bootstrap administrator of the Keycloak server |
| `KEYCLOAK_ADMIN_PASSWORD` | empty | required, at least 16 characters. `./run.sh auth init` writes a random value to `.env`. Never commit it |
| `KG_SYNC_CLIENT_SECRET` | empty | required, at least 16 characters: the secret of the `kgpoc-sync` service account, put into the realm when it is imported. `./run.sh auth init` writes a random value |
| `KEYCLOAK_DB_PASSWORD` | empty | the PostgreSQL password of the `auth-prod` profile (required for `KG_AUTH_PROFILE=prod`). `./run.sh auth init` writes a random value |
| `KEYCLOAK_LOG_LEVEL` | `info` | the Keycloak server log level |
| `KG_OIDC_ISSUER` | `http://127.0.0.1:<KEYCLOAK_PORT>/realms/kgpoc`; `https://...` with `KG_AUTH_PROFILE=prod` | the issuer every token must name exactly. An https address, or http on 127.0.0.1 only |
| `KG_OIDC_CA_FILE` | empty; `.state/keycloak-tls/ca.crt` with `KG_AUTH_PROFILE=prod` | a CA bundle (PEM) that the https calls to the issuer are checked against, in place of the system trust store. `./run.sh auth init` makes the local one ([sign-in](sign-in.md#https-for-auth-prod)) |
| `KEYCLOAK_TLS_DIR` | `./.state/keycloak-tls` | the folder with `ca.crt`, `server.crt` and `server.key` that `./run.sh auth init` writes and the `auth-prod` profile mounts read-only |
| `KG_OIDC_CLIENT` | `kgpoc-cli` | the public client `kgpoc auth login` uses; tokens issued to another client are refused by the command line |
| `KG_OIDC_AUDIENCE` | `kgpoc-api` | the audience every accepted access token must contain |

## Compose and ports

| Variable | Default | Accepted values and effect |
|---|---|---|
| `COMPOSE_PROJECT_NAME` | `kg-neo4j-poc` | names the containers, the network and the demo volume. Set a unique name to run a second clone side by side |
| `NEO4J_BOLT_PORT` | `17687` | host port for Bolt, bound to 127.0.0.1 |
| `NEO4J_HTTP_PORT` | `17474` | host port for Neo4j Browser, bound to 127.0.0.1 |
| `NEO4J_TEST_BOLT_PORT` | `17688` | Bolt port of the throwaway test database |
| `JAEGER_UI_PORT` | `16686` | host port of the Jaeger web page in the `observability` profile |
| `OTLP_HTTP_PORT` | `4318` | host port where the `observability` Jaeger receives OTLP/HTTP spans |
| `NEO4J_TEST_HTTP_PORT` | `17475` | HTTP port of the throwaway test database |

## Integration tests

| Variable | Default | Accepted values and effect |
|---|---|---|
| `NEO4J_TEST_URI` | `bolt://localhost:17688` | where the integration tests connect |
| `NEO4J_TEST_PASSWORD` | `NEO4J_PASSWORD` | only needed when the tests must use a different password than the container |
| `KG_TEST_MODELS` | empty | `local` makes every test load the real local models; `./run.sh models test` sets it. Tests marked `models` load them anyway and skip when they are missing |

## Which settings the tests change

`tests/conftest.py` sets `KG_READ_GUARD=direct`, `KG_MALWARE_SCANNER=signature` and `KG_OCR=none` for every unit test, and a requester (`KG_USER`, `KG_GROUPS`) in all four sample groups,
so the result does not depend on which tools are installed on the machine. The tests that use the real Tesseract,
ClamAV or LibreOffice skip when the tool is missing.

## Related

- [The configuration section of the project reference](reference.md#configuration) is the short version.
- [The troubleshooting page](troubleshooting.md) lists what each error message means.
- [Operations](operations.md) covers secrets, TLS, backup and upgrades.
