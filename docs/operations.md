# Operations guide

How to run, watch, back up and upgrade this proof of concept on one machine. It is written for the local setup that
`./run.sh` manages. For what the project is for, see [the use case](use-case.md); for the design,
[design-notes.md](design-notes.md). The last section lists what a real deployment still has to add.

## Configuration and secrets

Settings come from the environment, then `.env` (plain `KEY=value` lines, no quotes), then built-in defaults. A variable
already exported in your shell wins over `.env`. [`.env.example`](../.env.example) lists every setting.

| Rule | How it is enforced |
| --- | --- |
| `.env` is never committed | `.gitignore` lists it; only `.env.example` is tracked |
| Bad settings fail early with every problem listed | `run.sh` checks the project name, ports, password length and stray quotes before it starts Docker; the CLI checks backend, URI, log level, timeouts and numbers (exit status 2) |
| The development password stays on this machine | `kgpoc-local-only` is accepted only when `NEO4J_URI` points at `localhost`, `127.0.0.1` or `::1`; any other host needs a real `NEO4J_PASSWORD` |
| Passwords are at least 8 characters | Neo4j itself refuses shorter ones; both `run.sh` and the CLI say so before the container does |
| Secrets are not logged or echoed | the CLI never prints the password, and an authentication failure says which variables to check without repeating them |
| Remote servers use TLS | a non-local `NEO4J_URI` without `bolt+s://` or `neo4j+s://` logs a warning |
| Keycloak secrets are generated, not written by hand | `./run.sh auth init` fills `KEYCLOAK_ADMIN_PASSWORD`, `KG_SYNC_CLIENT_SECRET` and `KEYCLOAK_DB_PASSWORD` in `.env` with random values, sets the file to mode 600 and prints none of them; `./run.sh auth up` refuses to start when one is missing or shorter than 16 characters |
| The answering processes hold no administrator secret | `./run.sh ask`, `docs ask`, `docs search` and `api` sign in to Neo4j as `NEO4J_APP_USER` (`kgpoc_app`, created by `./run.sh up`, its random password in `.state/neo4j-app-password` at mode 600) with every query in read access mode; the Neo4j administrator password and the Keycloak administrator and database secrets are removed from their environment |
| No secret in the repository | `docker-compose.yml` and the realm file only refer to variables; the realm reads the service-account secret through a `${KG_SYNC_CLIENT_SECRET}` placeholder when it is imported |

For anything shared, put the password in the environment of the process (or a secret manager), not in a file in the
repository. Neo4j Community has no roles, so every account it knows can do everything; see "Least privilege" below.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/config-precedence-dark.svg">
    <img src="images/config-precedence-light.svg" alt="A setting is read from the shell first, then the .env file, then the built-in default. The result is checked as a whole. If every value is valid the command runs, otherwise it exits with status 2 and lists every problem." width="856">
  </picture>
</p>

### Keycloak

Keycloak runs in Docker Compose under the `auth-dev` or `auth-prod` profile ([sign-in](sign-in.md)). The production-like
profile stores its data in PostgreSQL (`keycloak-db`, volume `keycloak-db-data`) and starts Keycloak only when the
database is healthy. Both wait for `/health/ready` on the management port and then for the realm to answer, because a
first start reports healthy a few seconds before the realm import finishes. `./run.sh down` stops Keycloak with
everything else; `./run.sh reset` keeps Keycloak data, and `./run.sh auth reset` deletes it.

## Logging

Logs go to stderr so answers and tables on stdout can be piped. The default level is `WARNING`.

```bash
./run.sh --help                       # exit codes and where logs go
KG_LOG_LEVEL=INFO ./run.sh seed v1    # lifecycle: connected, release registered, validated, activated
uv run kgpoc --log-level DEBUG ask "Which appliances can cook Chicken wings in Convection mode?"
KG_LOG_FORMAT=json KG_LOG_LEVEL=INFO ./run.sh seed v1   # one JSON object per line for a log shipper
```

`./run.sh logs` follows the Neo4j container log instead. The container log is rotated (three files of 10 MB).

### Traces and metrics

`KG_OTEL=console` turns on OpenTelemetry and prints spans and metrics to stderr; the default `off` leaves the no-op API in place, so nothing is recorded or printed. Names follow the GenAI semantic conventions ([semantic-conventions-genai v0.1.0](https://github.com/open-telemetry/semantic-conventions-genai/releases/tag/v0.1.0), still at Development status, so names may change):

| What | Span | Metrics |
|---|---|---|
| A search | `retrieval` (INTERNAL) with `gen_ai.operation.name=retrieval`, `gen_ai.retrieval.top_k` and the search mode | `gen_ai.retrieval.duration` (seconds) |
| A call to Ollama | `{operation} {model}` (CLIENT) with `gen_ai.provider.name=ollama`, `gen_ai.request.model` and `gen_ai.usage.input_tokens` / `output_tokens` from the reply | `gen_ai.client.inference.duration`, `gen_ai.client.inference.usage.input_tokens` and `output_tokens` (counters), `gen_ai.client.inference.operation.input_tokens` and `output_tokens` (histograms), `gen_ai.client.embeddings.duration` |

A failed operation is marked with `error.type`. Question, prompt and document text is never recorded (the conventions make it opt-in because it is sensitive).

```bash
KG_OTEL=console ./run.sh docs search "Who supplies Sensor-Y?" 2> spans.json   # the hits on stdout, telemetry in the file
```

`KG_OTEL=otlp` sends the same spans over OTLP/HTTP to a collector (Jaeger, Grafana Tempo, an OpenTelemetry Collector). The exporter is in the optional `observability` dependency group, and the endpoint is the standard OTEL_EXPORTER_OTLP_ENDPOINT (default http://localhost:4318). Metrics are not pushed in this mode, since Jaeger takes none; read them from the API's `/metrics` endpoint instead. Without the group installed the run logs a warning and telemetry stays off. The `observability` compose profile runs Jaeger with traces kept in memory, on 127.0.0.1 only:

```bash
uv sync --group observability
docker compose --profile observability up -d jaeger
KG_OTEL=otlp ./run.sh docs search "Who supplies Sensor-Y?"
```

The spans then show at http://127.0.0.1:16686 under the service `kg-poc`. Stop Jaeger with `docker compose --profile observability stop jaeger`.

### TLS for Bolt and the API (optional)

Both links can be encrypted on a laptop with certificates from a local certificate authority. `./run.sh tls-certs` writes `ca.crt`, `server.crt` and `server.key` to `.state/tls` (ignored by git) for localhost and 127.0.0.1, valid 90 days; the CA key is never kept. The overlay `deploy/tls/compose.tls.yml` turns on the Bolt SSL policy with those files and sets the Bolt TLS level to REQUIRED, so a plain connection is refused; its health check speaks TLS too. Setting COMPOSE_FILE makes every `./run.sh` command use the overlay:

```bash
./run.sh tls-certs
export COMPOSE_FILE=docker-compose.yml:deploy/tls/compose.tls.yml
export NEO4J_CA_FILE=.state/tls/ca.crt
./run.sh up
./run.sh health
```

With `NEO4J_CA_FILE` the driver encrypts Bolt and checks the server certificate against that CA (keep `NEO4J_URI` as `bolt://` or `neo4j://`; the driver refuses a custom CA with the `+s` schemes). This is stronger than `bolt+ssc://`, which encrypts but checks nothing. For the API, `KG_API_TLS_CERT=.state/tls/server.crt` and `KG_API_TLS_KEY=.state/tls/server.key` make `./run.sh api` serve HTTPS; clients pass the CA, for example `curl --cacert .state/tls/ca.crt https://127.0.0.1:18000/healthz`. Checked live on a throwaway database: the CA-checked connection answers, while plain Bolt and a client that trusts only the system CAs are both refused; the API answered over HTTPS and refused plain HTTP and a client without the CA. Unset COMPOSE_FILE and run `./run.sh up` to go back to plain Bolt.

### Query plans

`tests/integration/test_query_plans.py` asks the golden questions on the test database through a tracing driver, then plans every distinct query the answer path ran with `EXPLAIN` and its own parameters. It fails when a query scans every node, joins a whole label scan in a Cartesian product, scans every mention to find a few, or looks up an id without an index. Loading a whole label on purpose (the entity graph for resolution) is allowed. Its first run found two counting queries that scanned every mention; the `mention_entity` index and a split visibility check fixed both. Run it after a schema change or a Neo4j upgrade:

```bash
./run.sh integration -k test_the_answer_path_queries_use_indexes
```

### Metrics endpoint

The API serves `GET /metrics` in the Prometheus text format, with no extra dependency: `kgpoc_http_requests_total` and the histogram `kgpoc_http_request_duration_seconds` per method, route template and status (a path no route serves counts as `other`, so labels stay few), and `kgpoc_answers_total` per rung. Neo4j Community has no metrics endpoint of its own (Prometheus metrics are an Enterprise feature), so this, `./run.sh health --json` and the logs are what a scraper reads. Point a Prometheus `scrape_configs` job at `127.0.0.1:18000`, or read it by hand:

```bash
curl -s http://127.0.0.1:18000/metrics
```

## Health and readiness

```bash
./run.sh health          # human readable
./run.sh health --json   # for a script
```

It checks the server and edition, that the database is online and writable, that every constraint exists and every
index (including the full-text index) is online, and that the active release has both its graph and passage artifacts.
Exit status 0 means ready, 1 means a check failed (for example no release yet: run `./run.sh seed`), 2 means Neo4j
could not be reached or rejected the password. The container also has its own Docker healthcheck, which
`./run.sh up` waits for.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/health-checks-dark.svg">
    <img src="images/health-checks-light.svg" alt="Health runs four checks: the Neo4j server, the database, constraints and indexes, and the active release. Exit 0 means ready, 1 means a check failed, 2 means Neo4j could not be reached." width="608">
  </picture>
</p>

## Exit status

| Status | Meaning |
| --- | --- |
| 0 | success |
| 1 | the work failed: a release did not validate, a dataset is missing, a health check failed, a Neo4j request was rejected, or an unexpected error (one line on stderr; add `--log-level DEBUG` for the traceback) |
| 2 | fix the setup: bad arguments, invalid settings, or Neo4j unreachable or unauthorized |
| 3 | over budget: the estimated cost of `docs ingest` or `docs reingest` is above `KG_SPEND_CAP`, so it stopped before it started and nothing was read or written |
| 130 | interrupted with Ctrl-C |

## Connections, retries and transactions

- The driver opens connections with a 10 s timeout, waits up to 30 s for a pooled connection, and recycles connections
  after 30 minutes. At start-up a server that is still booting is retried three times with exponential backoff; a wrong
  password is never retried. All three are settings (`NEO4J_CONNECT_TIMEOUT`, `NEO4J_CONNECT_RETRIES`,
  `NEO4J_RETRY_SECONDS`).
- Every query runs as a managed transaction, so the driver retries transient errors for 15 s. That is safe because each
  write is a `MERGE` keyed by release id and a unique id: repeating a write changes nothing.
- A build that stops half way (the server drops, a store errors) is marked `failed`, and its partial graph and passage
  artifacts are removed. A candidate that was never validated cannot be activated.
- Constraints and indexes use `IF NOT EXISTS`, so `./run.sh up` can run any number of times.
- `./run.sh seed` twice creates two immutable releases with identical content; readers move from the first to the second
  in one pointer write, and `./run.sh release rollback` moves them back.
- The release id is allocated from the count of releases. Two writers publishing at the same moment would collide on
  the unique constraint, and the second one fails cleanly instead of overwriting.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/connection-retries-dark.svg">
    <img src="images/connection-retries-light.svg" alt="How a command reaches Neo4j. The command connects. If Neo4j is still booting it retries up to three times with backoff. A wrong password stops it at once with exit status 2, and so does running out of retries. Once connected, a managed transaction runs. A transient error is retried for up to fifteen seconds. A commit finishes the command." width="776">
  </picture>
</p>

## Backup and restore

Neo4j Community has no online backup, so the script stops the container for a consistent copy of the data volume and
starts it again.

```bash
./run.sh backup                                  # backups/neo4j-data-<timestamp>.tar.gz
./run.sh backup /path/to/before-upgrade.tar.gz   # or choose the file
./run.sh restore backups/neo4j-data-<timestamp>.tar.gz --yes
```

`restore` replaces everything in the demo volume with the archive, so it will not run without `--yes`. It then starts
Neo4j and re-applies the (idempotent) schema. Checks after a restore: `./run.sh release list` and `./run.sh health`.
`backups/` is ignored by git. Copy backups off the machine if the data matters; a volume on the same disk is not a
backup of the disk.

The release history, the active pointer and every artifact live in that one volume, so one archive is a complete,
consistent state. The datasets in `data/` rebuild everything else: if the volume is lost, `./run.sh up` then
`./run.sh seed v1` recreates it.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/backup-restore-dark.svg">
    <img src="images/backup-restore-light.svg" alt="Backup and restore. Backup runs the backup command, stops the container, archives the data volume and starts the container again. Restore runs the restore command with the yes flag, replaces the volume with the archive, starts Neo4j and applies the schema, then checks the release list and health." width="816">
  </picture>
</p>

## Upgrade path

**Neo4j image.** The image in `docker-compose.yml` is pinned by tag and digest, so nothing changes until you change it.

1. `./run.sh backup`
2. Read the Neo4j release notes for the target version (store format, Cypher changes, removed settings).
3. Find the digest of the multi-architecture index: `docker buildx imagetools inspect neo4j:<new-tag>` and copy the
   `Digest:` line.
4. Change the `image:` line in `docker-compose.yml` to `neo4j:<new-tag>@sha256:<digest>`.
5. `./run.sh up`, then `./run.sh health`, then `./run.sh verify`.
6. To go back: `./run.sh down`, put the old `image:` line back, `./run.sh restore <backup> --yes`. A newer store format
   cannot be opened by an older server, so the backup is the way back, not a version change alone.

**Python dependencies.** `uv.lock` pins every package. `./run.sh check` fails if it no longer matches `pyproject.toml`
(`uv lock --check`), and every `uv` call from `run.sh` uses `--locked`. To upgrade one package:
`uv lock --upgrade-package neo4j`, then `./run.sh verify`, then commit `uv.lock`.

**Data model.** `SCHEMA_VERSION` in `src/kg_poc/domain/ontology.py` is stored in every release manifest. A change to the
model builds a new release beside the old one; nothing is migrated in place.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/upgrade-path-dark.svg">
    <img src="images/upgrade-path-light.svg" alt="Upgrading the Neo4j image. Back up, read the release notes and pin the new image digest, then run up, health and verify. If there is a problem, stop Neo4j, restore the backup and put the old image line back." width="572">
  </picture>
</p>

## Resource limits and container hardening

`docker-compose.yml` gives each Neo4j container: a 1.5 GB memory limit (heap 512 MB plus 256 MB page cache plus
overhead), 2 CPUs, a 512 process limit, `no-new-privileges`, every Linux capability dropped (`cap_drop: [ALL]`; it runs as the
unprivileged uid 7474), a 60 s stop grace period so the database shuts down cleanly, and rotated logs. Ports bind to
`127.0.0.1` only. `LOAD CSV` may not read files from the server (`dbms.security.allow_csv_import_from_file_urls`).
Lower the heap and page cache in the same file on a small machine.

The Keycloak containers drop every capability too. Jaeger also runs with a read-only root filesystem, since its
traces live in memory. Two things are left as they are on purpose: Neo4j and Keycloak keep a writable root
filesystem, because their start scripts write the configuration and install the GDS plugin or build the server at
start; and PostgreSQL keeps its default capabilities, because its entrypoint starts as root to set the owner of the
data folder before it switches to the postgres account.

Inside the database, three settings stop a runaway query on the server, whatever client sent it: a transaction is
stopped after 300 s (`db.transaction.timeout`), one transaction may use at most 256 MB of heap
(`db.memory.transaction.max`) and all running transactions together at most 384 MB
(`db.memory.transaction.total.max`). A stopped transaction is rolled back and the client gets an error. The answering
path has a tighter limit of its own (5 s and 100 rows). Raise the two memory settings with the heap.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/container-limits-dark.svg">
    <img src="images/container-limits-light.svg" alt="Your laptop reaches the Neo4j container only on 127.0.0.1. The container has a 1.5 GB memory limit, 2 CPUs, a 512 process limit, no new privileges, a 60 second clean stop and rotated logs." width="900">
  </picture>
</p>

## Security notes

- **Injection.** Every Cypher statement is a module constant that receives values as parameters. Nothing builds a query
  from user text, and a unit test reads the adapters' source and fails if a query is an f-string, a concatenation or a
  formatted string. Free text that reaches the full-text index is reduced to plain alphanumeric terms first (an
  integration test sends hostile input). Command-line input is length-limited and checked (release ids, dataset names,
  question text) before anything runs.
- **Least privilege.** Answering only reads. Publishing writes nodes and creates schema, so `seed`, `release`,
  `docs ingest` and the other publishing commands use the administrator account. The answering commands (`ask`,
  `docs ask`, `docs search`, `api`) use their own account, `NEO4J_APP_USER`, which `./run.sh up` creates with a random
  password, and run with `KG_NEO4J_READ_ONLY=1`: every query is routed as a read and every session opens in read access
  mode, so Neo4j itself refuses a write ("Writing in read access mode not allowed"), and `execute_write` is refused
  before it is sent. Their environment carries no administrator secret. Template Cypher runs through
  `Neo4jReadOnlyRunner` (a time and row limit, only `gds.*` procedures). Integration tests prove that the answering
  account answers questions, cannot publish, reset or create schema, and that a write, a write in a subquery and a write
  procedure are all refused.
- **Paths around the access filter.** Document access rules are enforced by the application, not by Neo4j. Bolt, the
  HTTP API and Neo4j Browser are published on 127.0.0.1 only (the auth-prod database publishes no port at all), and an
  integration test proves the Bolt and HTTP ports do not answer on this machine's network address.
  **Residual risk:** Neo4j Community has no role-based access control. The `kgpoc_app` account is not limited inside
  the database: the read access mode is a property of each transaction the app opens, so anyone on this machine who
  has that password (or the administrator password) can open a write transaction or read every document in Neo4j
  Browser, past the access rules. The full fix is Neo4j Enterprise or Aura: a reader role for the answering account
  (`GRANT MATCH` and `TRAVERSE` only, no write), a publisher role for ingest, and, for per-document rules inside the
  database, property-based access control or one database per audience.
- **Network.** Bolt is plain text on the loopback interface by default. The optional TLS profile below encrypts Bolt
  and the API with a local certificate authority; any other host needs `bolt+s://` or `neo4j+s://` with a real
  certificate.
- **Supply chain.** The image is pinned by digest and the Python packages by `uv.lock` with hashes.
  `./run.sh deps-audit` checks every locked package against the public advisory databases and exits non-zero on a
  known vulnerability. `./run.sh scan-images` does the same for the container images: Trivy, run in Docker and pinned
  by digest, reads each Compose image from its registry by digest and fails on a HIGH or CRITICAL finding that has a
  fix. A finding that cannot be fixed yet goes in `deploy/scan/trivyignore.yaml` with the package, the fixing version,
  the reason and an `expired_at` date, so the scan fails again on that date. The first run downloads the vulnerability
  database (about a minute); later runs take about 10 seconds. It needs the network, so it is a separate gate and not
  part of `verify`.
- **Data.** The manuals are sample files without access lists. The document corpus has them: every question reads only
  the documents its requester may read, deny by default, and denials are audited by id ([protection](protection.md)).
  The requester comes from a Keycloak sign-in: `auth login` on the command line, a bearer token on the HTTP API, both
  checked for signature, issuer, audience and expiry ([sign-in](sign-in.md)). A typed `--user` still works for offline
  and development use, is labeled `stated` in the audit trail, and `KG_AUTH=oidc` turns it off.
- **Sign-in secrets.** `./run.sh auth init` writes the Keycloak administrator, database and sync client secrets at
  random into the gitignored `.env`; nothing prints them. Tokens of `auth login` live in the macOS Keychain. The sync
  client may only read users and groups (the integration tests prove it cannot change them).

## Running the document corpus week by week

The sections above cover the database and the release protocol of the first slice. The document corpus has its own routine; each step names the command and where it is explained.

| When | What | Command | Details |
|---|---|---|---|
| Every day | Run the canary questions; a failure is a non-zero exit code a scheduler can alert on | `./run.sh docs canary` | [running](running.md) |
| Every day | Check readiness | `./run.sh health --json` | [Health and readiness](#health-and-readiness) |
| Every week | Review the gap log: questions asked more than once at the top, then each reason | `./run.sh docs gaps` | [running](running.md#the-gap-log-and-the-weekly-review) |
| Every week | Answer the merge queue: pairs the judge could not decide | `./run.sh docs graph review` then `docs graph decide` | [entity graph](entity-graph.md) |
| Every week | Read the numbers: share answered, partial and declined, thumbs-up rate, p95 answer time, files in review, duplicate-looking entities | `./run.sh docs metrics` | [running](running.md#metrics) |
| Every hour, and when the source's rights change | Apply the source's access rules without re-reading text; each change is audited as `acl_change`. A launchd job or cron line can run it on a schedule (see below) | `./run.sh docs acl-refresh FOLDER` | [sign-in](sign-in.md#when-the-sources-rights-change) |
| When files change | Read again only what changed; `--dry-run` first | `./run.sh docs reingest FOLDER --dry-run` | [running](running.md#re-ingest-read-again-only-what-changed) |
| After a re-ingest | Rebuild the graph and the vector index, then compare with the accepted baseline | `./run.sh docs graph build`, `./run.sh docs index`, `./run.sh docs compare` | [running](running.md) |
| When a document must go | Remove it and the facts only it supported | `./run.sh docs delete DOC_ID` | [running](running.md#deleting-a-document) |
| Before a risky change | Save the volume | `./run.sh backup` | [Backup and restore](#backup-and-restore) |

A schedule for the rights refresh, as a cron line (`crontab -e`) on the machine that runs the POC. It writes no secret
and needs none: the refresh reads the source folder and the store only.

```text
0 * * * * cd ~/Documents/workspace/kg-neo4j-poc && ./run.sh docs acl-refresh data/docint/corpus --by "hourly refresh" >>results/acl-refresh.log 2>&1
```

A non-zero exit means the refresh failed; the rules stored before it stay in force.

To watch for drift without applying it (for example where a person must approve each rights change), schedule the
check instead. It changes nothing, prints the documents whose stored rules differ from the source, and exits with
status 1 when there are any:

```text
30 * * * * cd ~/Documents/workspace/kg-neo4j-poc && ./run.sh docs acl-refresh data/docint/corpus --check >>results/acl-drift.log 2>&1 || echo "access rules drifted" >>results/acl-drift.log
```

Questions do not run this check themselves: a question does not know which source folder a document came from, and
reading the source on every question would slow every answer. The stored rules are what every question obeys.

### Monitoring

There is no separate metrics server. The HTTP API serves `GET /metrics` in the Prometheus text format
([sign-in](sign-in.md)); everything else an alert needs is a command with an exit code or a line of output:

- `./run.sh health` exits 1 when the server, the schema or the active release is missing.
- `./run.sh docs canary` exits 1 when a canary question changes rung or loses its source.
- `./run.sh docs check` and `./run.sh docs graph check` exit 1 on a broken integrity rule.
- `./run.sh docs metrics` prints the numbers to graph; pipe it to whatever collects them.

### Rollback, two kinds

- The first-slice release protocol rolls back with `./run.sh release rollback`: one pointer write, no rebuild.
- The corpus has no release pointer. To undo a bad ingest, restore the volume taken before it (`./run.sh restore FILE --yes`), or ingest the previous version of the folder again. `./run.sh docs compare --accept` records the answers you accepted, so the next `docs compare` shows what a change moved.

### When something goes wrong

| Symptom | Likely cause | First step |
|---|---|---|
| `health` not ready | Neo4j down or schema missing | `./run.sh up`, then `./run.sh status` |
| Many questions decline after a re-ingest | The vector index is behind the chunks | `./run.sh docs index` |
| A vendor appears twice in the graph | Names differ more than the rules allow | `./run.sh docs graph review`, then `docs graph decide` |
| A wrong merge | A judge or a person said "same" | `./run.sh docs graph undo SAME_AS_ID`; neither entity was deleted |
| A file is rejected | Front door stopped it (type, size, password, scanner) | read the reason in the `docs ingest` report |
| A scanned page gives no text | No OCR engine on the machine | set `KG_OCR` and install the engine, then `docs reingest` |
| Answers cite an old price | Two versions are valid | ask with `--as-of DATE`; the answer warns when versions disagree |

## What a real deployment still needs

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/production-gap-dark.svg">
    <img src="images/production-gap-light.svg" alt="This proof of concept compared with what a real deployment adds: a secret manager, per-service roles, TLS, metrics and alerts, off-site backups with restore drills, and a replicated cluster." width="900">
  </picture>
</p>

See the "Production readiness" table in the [README](reference.md#production-readiness) and the [production readiness page](production-readiness.md), which has the checklist and a recommendation for each swap.
