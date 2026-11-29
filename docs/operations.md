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

For anything shared, put the password in the environment of the process (or a secret manager), not in a file in the
repository. Neo4j Community has a single user; see "What a real deployment still needs" below.

## Logging

Logs go to stderr so answers and tables on stdout can be piped. The default level is `WARNING`.

```bash
./run.sh --help                       # exit codes and where logs go
KG_LOG_LEVEL=INFO ./run.sh seed v1    # lifecycle: connected, release registered, validated, activated
uv run kgpoc --log-level DEBUG ask "Which appliances can cook Chicken wings in Convection mode?"
KG_LOG_FORMAT=json KG_LOG_LEVEL=INFO ./run.sh seed v1   # one JSON object per line for a log shipper
```

`./run.sh logs` follows the Neo4j container log instead. The container log is rotated (three files of 10 MB).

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

## Exit status

| Status | Meaning |
| --- | --- |
| 0 | success |
| 1 | the work failed: a release did not validate, a dataset is missing, a health check failed, a Neo4j request was rejected, or an unexpected error (one line on stderr; add `--log-level DEBUG` for the traceback) |
| 2 | fix the setup: bad arguments, invalid settings, or Neo4j unreachable or unauthorized |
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

## Backup and restore

Neo4j Community has no online backup, so the script stops the container for a consistent copy of the data volume and
starts it again.

```bash
./run.sh backup                                  # backups/neo4j-data-<timestamp>.tar.gz
./run.sh backup /path/to/before-upgrade.tar.gz   # or choose the file
./run.sh restore backups/neo4j-data-20261129-120334.tar.gz --yes
```

`restore` replaces everything in the demo volume with the archive, so it will not run without `--yes`. It then starts
Neo4j and re-applies the (idempotent) schema. Checks after a restore: `./run.sh release list` and `./run.sh health`.
`backups/` is ignored by git. Copy backups off the machine if the data matters; a volume on the same disk is not a
backup of the disk.

The release history, the active pointer and every artifact live in that one volume, so one archive is a complete,
consistent state. The datasets in `data/` rebuild everything else: if the volume is lost, `./run.sh up` then
`./run.sh seed v1` recreates it.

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

## Resource limits and container hardening

`docker-compose.yml` gives each Neo4j container: a 1.5 GB memory limit (heap 512 MB plus 256 MB page cache plus
overhead), 2 CPUs, a 512 process limit, `no-new-privileges`, a 60 s stop grace period so the database shuts down
cleanly, and rotated logs. Ports bind to `127.0.0.1` only. Lower the heap and page cache in the same file on a small
machine.

## Security notes

- **Injection.** Every Cypher statement is a module constant that receives values as parameters. Nothing builds a query
  from user text, and a unit test reads the adapters' source and fails if a query is an f-string, a concatenation or a
  formatted string. Free text that reaches the full-text index is reduced to plain alphanumeric terms first (an
  integration test sends hostile input). Command-line input is length-limited and checked (release ids, dataset names,
  question text) before anything runs.
- **Least privilege.** Answering only reads. Publishing writes nodes and creates schema. Neo4j Community has one
  administrator, so this proof of concept connects as that user. With Neo4j Enterprise or Aura, create a read-only role
  for the answering path and a publisher role for `seed` and `release`, and run `up` (schema) with an administrator.
- **Network.** Bolt is plain text on the loopback interface here. Use `bolt+s://` or `neo4j+s://` with a certificate for
  any other host.
- **Supply chain.** The image is pinned by digest and the Python packages by `uv.lock` with hashes.
- **Data.** The manuals are sample files. A real deployment decides who may read which manual and adds that to the
  graph and the query path.

## What a real deployment still needs

See the "Production readiness" table in the [README](../README.md#production-readiness).
