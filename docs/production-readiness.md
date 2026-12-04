# Production readiness

This is a proof of concept that runs on one machine. The parts that cost the most to fix later (configuration, failure
handling, repeatable writes, reproducible builds) are built the way a deployment needs them, and the parts that need real
infrastructure are listed here with a concrete recommendation, not hidden. The short table of the same ground is in the
[project reference](reference.md#production-readiness); the day-to-day commands are in the [operations guide](operations.md).

Everything on this page was checked on a Mac with Docker Desktop. Nothing here needs a hosted service, and nothing on this
page adds one.

## What is production-grade today

| Area | What it does | How to see it |
|---|---|---|
| Configuration | Every setting is read in one place and checked at start; all problems are listed in one error and the program exits with status 2 before it connects to anything | `tests/unit/test_production_readiness.py`; [configuration reference](configuration.md) |
| Secrets | The password is never printed or logged (not in logs, errors or the text form of the settings). The development password is refused for any Neo4j that is not on this machine. `.env` is ignored by git | `test_secrets_never_reach_the_logs`, `test_the_password_is_not_in_the_text_form_of_the_settings` |
| Structured logs | `KG_LOG_FORMAT=json` writes one JSON object per line to stderr for a log shipper; answers and tables stay on stdout | `KG_LOG_FORMAT=json KG_LOG_LEVEL=INFO ./run.sh seed v1` |
| Health and readiness | `./run.sh health [--json]` checks the server, the database, the schema and the active release (exit 0 ready, 1 not ready, 2 unreachable). The container has its own Docker healthcheck. `./run.sh docs canary` is a scheduled question that exits 1 when an answer drifts | [health and readiness](operations.md#health-and-readiness) |
| Timeouts and retries | Neo4j: connect timeout, start-up retries with backoff, transactions retried after a transient error. Model service (Ollama): a time limit per call and bounded retries with a doubling wait for no connection, timeout, HTTP 429 and 5xx; a rejected request (4xx) is never repeated | `NEO4J_CONNECT_TIMEOUT`, `NEO4J_CONNECT_RETRIES`, `NEO4J_RETRY_SECONDS`, `KG_OLLAMA_TIMEOUT`, `KG_OLLAMA_RETRIES` |
| Repeatable writes | Writes are `MERGE` on unique constraints. A file is identified by its hash, so `docs reingest` reads only what changed and a second run on an unchanged folder reads nothing | [the re-ingest step](flow/07-use-and-operate/04-monitoring-and-reingest.md) |
| Reproducible builds | `uv.lock` pins every package with hashes and is enforced (`--locked`, `uv lock --check`); runtime dependencies have upper bounds; Python 3.12 is pinned; the Neo4j image is pinned by tag and digest | `./run.sh check` |
| Container hardening | Neo4j runs as its own unprivileged account (`user: "7474:7474"`, process 1 included), with `no-new-privileges`, memory, CPU and process limits, server-side transaction time and memory limits (`db.transaction.timeout` 300 s, `db.memory.transaction.max` 256 MB, `db.memory.transaction.total.max` 384 MB), log rotation and ports bound to 127.0.0.1 only | `docker compose exec neo4j ps -eo user,pid,comm` |
| Backup and restore | `./run.sh backup` and `restore` of the data volume, with a drill that proves it: back up, change the data, restore, check the change is gone | `./scripts/restore_drill.sh`; the recorded run is in [`examples/ops/restore-drill.txt`](../examples/ops/restore-drill.txt) |
| Access control | Every question carries a requester and reads only the documents its stored access rules allow, deny by default, in search, on every graph hop, in communities, tables and counts; denials are audited by id | `tests/unit/test_access_control.py`, [protection](protection.md) |
| Injection and input | Cypher is parameterized only (a test enforces it); document text is data, flagged when it gives orders; every CLI argument has length and format limits | `test_no_query_is_built_from_strings`, [protection](protection.md) |
| Quality gate | `./run.sh verify` runs lint, format, strict types, unit tests (coverage floor 95%), a clean start, seed, demo, health, an offline demo and the integration tests against a real Neo4j, then prints a PASS/FAIL table | `./run.sh verify` |

### The restore drill

`scripts/restore_drill.sh` runs against the demo database and ends with the data as it was when the backup was taken:

```bash
./scripts/restore_drill.sh
```

The recorded run (Neo4j 2026.10.2 in Docker on a Mac; the temporary backup was 576 KB):

```text
$ ./run.sh release list
release  status     created_at                 dataset
R0001    active     2026-11-30T05:03:00+00:00  v1
$ ./run.sh backup <tmp>/drill.tar.gz

==> stopping neo4j for a consistent copy (Community edition has no online backup)
backup written: <tmp>/drill.tar.gz (576K)
    [PASS] golden-questions      7/7 passed
  activated: readers now use R0002 (previous: R0001)
$ ./run.sh release list
release  status     created_at                 dataset
R0001    retired    2026-11-30T05:03:00+00:00  v1
R0002    active     2026-11-30T05:08:39+00:00  v2
$ ./run.sh restore <tmp>/drill.tar.gz --yes

==> stopping neo4j and replacing the demo volume with drill.tar.gz
constraints and indexes are in place
Neo4j is up: bolt://localhost:17687  (browser: http://localhost:17474)
$ ./run.sh release list
release  status     created_at                 dataset
R0001    active     2026-11-30T05:03:00+00:00  v1
$ ./run.sh health
[OK]   server          Neo4j Kernel 2026.10.2 community
[OK]   database        neo4j online (read-write)
[OK]   schema          13/13 constraints, 18 indexes
[OK]   active-release  R0001 (v1), graph and passage artifacts complete
ready
restore drill passed: the data is what it was when the backup was taken
```

A backup of a volume on the same disk is not a backup of the disk. Copy the archive off the machine.

## What a production deployment would swap

| Part | Today | Recommendation | Why, and what to do about it |
|---|---|---|---|
| Embedder | A small local model (`all-MiniLM-L6-v2`, 384 dimensions) after `./run.sh models`; without it the hashing fallback (`hashing-256`), which matches shared words, not meaning. The saved guides were captured offline with the fallback, so their scores for unrelated chunks are close together (see [the vector index step](flow/06-knowledge-stores/02-vector-index.md)) | Keep the local model for a pilot, or set `KG_EMBED_MODEL` to a larger embedding model served by Ollama or another service, and keep hybrid search (keyword plus vector) | A paraphrase such as `terminate the agreement` for `end this agreement` needs meaning. The stored model name is kept with each vector, so a mix is visible. After a change run `./run.sh docs index`, then `./run.sh docs canary` and `docs compare` to see what moved |
| Vision model | None by default. Charts are read by pairing printed numbers with labels; photographs and vector charts stay captions ([the vision step](flow/04-understanding/01-vision-model.md)). `KG_PAGE_VLM` can read scanned pages with a local vision model, each line checked against OCR ([document types](document-types.md)) | Set `KG_VISION_MODEL` to a vision-capable model and keep the caption `check against the image`. Measure it on your own charts first | The Ollama path is tested with a fake HTTP post only, so no accuracy is claimed. Compare answers on a set of real pages before trusting it |
| Neo4j edition and clustering | Community edition: one database, no roles (the answering account `kgpoc_app` can do everything an administrator can), no online backup, no cluster | Enterprise or Aura for production: a cluster across zones, a read-only role for the answering service and a publisher role for ingest, online backup | Community stays right for a proof of concept. The code takes the address and credentials from settings, so the move is a configuration change plus roles. A per-service role also turns today's per-query read-only guard into a database rule |
| Secrets | `NEO4J_PASSWORD` from the environment or a git-ignored `.env` | A secret manager or orchestrator secrets that inject the value at run time, with rotation, and one configuration per environment | The program never prints the password and refuses the development one for a remote database, so the swap is where the value comes from, not how it is used |
| Malware scanning | Local signature checks; ClamAV is not installed on this machine, so no antivirus signatures were checked in this guide | Install ClamAV, run `freshclam` on a schedule (at least daily), set `KG_MALWARE_SCANNER=clamav` so an unscanned file is held, and alert when the signature database is old | `auto` falls back to the local check when ClamAV cannot scan, which is right for a laptop and wrong for production. For Office files consider converting in a sandbox |
| Observability | JSON logs, `./run.sh health --json`, `docs metrics`, `docs gaps`, `docs canary` and an append-only audit trail, all as commands | Ship the JSON logs to a central store, export `docs metrics` on a schedule to the metrics system the team uses, probe readiness with `health --json`, run `docs canary` as a synthetic check and alert on its exit code, ship the audit trail | The HTTP API serves `GET /metrics` in the Prometheus text format, and `KG_OTEL=otlp` sends spans to Jaeger or another OTLP collector; there is no metrics server and no dashboards. The HTTP API returns an `X-Request-ID` on every response and logs one access line per request with it |
| Language models | Rules for extraction, routing and writing; an Ollama writer and extractor exist; the writer and the `KG_PAGE_VLM` page reader also pass opt-in tests against a real local Ollama (`./run.sh ollama-test`), the extractor is tested with fake posts only | Evaluate `KG_EXTRACT_MODEL` and `KG_ANSWER_MODEL` on the golden questions before use; keep the claim checker on | The checker strips claims the cited text does not support, so a better writer cannot make an unsupported statement appear |
| Transport | Plain Bolt on the loopback interface; an optional TLS profile requires TLS on Bolt and serves the API over HTTPS with a local CA | `neo4j+s://` with certificates from the team's CA for every hop | A warning is printed for a non-local address without TLS |

## Checklist

Statuses are honest: **done** is built and has a test or a recorded run; **partial** says what is missing; **not built**
means a deployment must add it; **separate task** means it is planned work outside this proof of concept.

| Item | Status | Detail |
|---|---|---|
| Settings validated at start with clear errors | done | every problem in one message, exit 2 |
| No secrets in logs or settings output | done | tested for logs, errors and `repr` |
| Development password refused for a remote database | done | tested |
| Structured (JSON) logging option | done | `KG_LOG_FORMAT=json`; the HTTP API adds a `request_id` to each line and an `X-Request-ID` header |
| Health and readiness checks | partial | release layer, schema, server and a Docker healthcheck; there is no document-layer item in `health`, so `docs canary` and `docs metrics` cover the document side |
| Timeouts and retries on Neo4j | done | tested with a fake driver |
| Timeouts and retries on Ollama | done | added in this pass; tested with scripted replies; no circuit breaker |
| Idempotent writes and re-ingest | done | `MERGE` writes; unchanged files skipped by hash |
| Pinned dependencies | done | `uv.lock` with hashes, enforced; upper bounds on runtime dependencies. Development tools have lower bounds only, held by the lock |
| Dependency and image vulnerability scan | done | `./run.sh deps-audit` checks every locked Python package with pip-audit (pinned); `./run.sh scan-images` scans every Compose image by its digest with Trivy (pinned, in Docker) and fails on HIGH or CRITICAL findings with a fix. The findings in the pinned images on 2026-12-04 are accepted in `deploy/scan/trivyignore.yaml`, each with the fixing version and an expiry of 2027-01-04. Both need the network, so they are separate gates, not part of `verify` or CI |
| Image pinned by digest | done | tag and digest in `docker-compose.yml` |
| Non-root container | done | `user: "7474:7474"` and every capability dropped; checked with `ps`; the root filesystem stays writable because the start script writes the configuration and installs GDS (Jaeger's is read-only) |
| Backup and restore documented and tested | done | the restore drill above; off-site copies and recovery objectives not built |
| TLS | partial | optional profile: Bolt with the TLS level REQUIRED and the API over HTTPS, both with a local CA (`./run.sh tls-certs`, [operations](operations.md#tls-for-bolt-and-the-api-optional)); the default stays plain on loopback, and the `auth-prod` Keycloak profile still serves plain HTTP on 127.0.0.1 |
| Sign-in and token checks | done | Keycloak through Docker Compose (`auth-dev`, `auth-prod` on PostgreSQL), device code and PKCE logins, tokens in the system credential store, local signature, issuer, audience and expiry checks, the HTTP API with bearer tokens and limits; proven by `tests/unit/test_auth_*.py`, `tests/unit/test_api.py`, `tests/integration/test_keycloak.py` and, for the `auth-prod` profile, `tests/integration/test_keycloak_prod.py` |
| Leakage across users | done | `tests/unit/test_leakage.py` and the four-user scene of the [sign-in walkthrough](sign-in-walkthrough.md) |
| Keycloak for a real deployment | partial | the `auth-prod` profile runs production mode on PostgreSQL on one machine, over HTTPS on 127.0.0.1 with a local CA (`./run.sh auth init`); still needed: a certificate from the team's CA and a public hostname, clustering, a managed database with backups, an upstream directory (LDAP or SCIM), real users instead of the demo realm's made-up accounts, and admin event polling to drop cached memberships at once |
| Per-document access control | partial | every question carries a requester and reads only what the stored access rules allow, deny by default, with a denial audit; the requester comes from a Keycloak sign-in (command line and HTTP API, [sign-in](sign-in.md)); the answering commands use their own Neo4j account in read access mode with no administrator secret, and Bolt and Browser listen on 127.0.0.1 only; still open: anyone on this machine with a Neo4j password can read past the rules in Browser or Bolt, because the Community edition has no roles (Enterprise or Aura roles are the full fix, [operations](operations.md#security-notes)) |
| Real malware signatures | partial | ClamAV adapter tested with the real `clamscan` and a one-line database where installed; not installed on this machine |
| Local embedding, re-ranking and name models | done | `./run.sh models` installs pinned models; `./run.sh models test` runs the golden questions and the red-team set on them; the saved guides use the offline fallbacks |
| Vision and language models | partial | Ollama adapters are tested with fakes, and the writer and the `KG_PAGE_VLM` reader with real pinned models in the opt-in `./run.sh ollama-test` (5 passed on the reference Mac, [answers](answers.md#real-ollama-tests)); the HHEM judge and the `KG_PAGE_VLM` page reader were run once on the one-PDF corpus (recorded in [answers](answers.md) and [document types](document-types.md)); none ran in the saved guides |
| Cost limit | done | `KG_SPEND_CAP` stops `docs ingest` and `docs reingest` before they start (exit status 3); the first run has no estimate |
| Metrics, dashboards and alerting | partial | `GET /metrics` on the API and commands with exit codes; no metrics server, dashboards or alerts |
| High availability | not built | one container, `restart: unless-stopped` |
| Hosted automation | partial | `.github/workflows/ci.yml` runs `./run.sh check` and `./run.sh unit` on Linux for pull requests and `main` (no Docker, docs-only changes skipped); `./run.sh verify` runs every gate, integration included, locally |
| Software bill of materials and signed images | partial | `./run.sh sbom` writes a CycloneDX 1.5 bill of materials of the runtime packages from `uv.lock`; images are pinned by digest but not signed or attested here |

## What changed in this pass

- `KG_OLLAMA_TIMEOUT` and `KG_OLLAMA_RETRIES`: the model-service call had a fixed 180 second limit and no retry.
- The Neo4j password no longer appears in the text form of the settings.
- The Neo4j container starts as an unprivileged user from the first process, not only after the entrypoint drops privileges.
- `scripts/restore_drill.sh` and its recorded run: backup and restore were documented and tested with a fake Docker; now a real round trip is on record.
- The runtime dependency `pillow` has an upper bound.

## Best-practice audit (December 2026)

A pass over the repository against the sources below. **present** was already there; **fixed** was added in this
audit; **partial** and **not applicable** give the reason.

| Practice | Source | Status | Detail |
|---|---|---|---|
| Locked, reproducible dependencies | [uv locking](https://docs.astral.sh/uv/concepts/projects/sync/) | present | `uv.lock` with hashes, `uv lock --check` in `./run.sh check`, `--locked` everywhere |
| Bounded build backend and optional extras | [PyPA pyproject guide](https://packaging.python.org/en/latest/guides/writing-pyproject-toml/) | fixed | `hatchling` and the `models` group have upper bounds |
| Typed public API and docstrings | [mypy strict](https://mypy.readthedocs.io/en/stable/command_line.html#cmdoption-mypy-strict) | present | mypy strict, `py.typed`, ruff `D` with the Google style |
| Wider lint rules | [ruff rules](https://docs.astral.sh/ruff/rules/) | fixed | adds blind except, pathlib, timezone, logging, async, FastAPI, commented-out code, builtins shadowing and others; `PERF` left out because its hits are style only |
| Strict test runner | [pytest strict mode](https://docs.pytest.org/en/stable/reference/reference.html#confval-strict) | fixed | `strict = true` and warnings are errors; this found duplicate test ids and two unclosed test servers |
| Coverage floor in the tool itself | [coverage.py fail_under](https://coverage.readthedocs.io/en/latest/config.html#report-fail-under) | fixed | `fail_under = 95`, so a plain `pytest` run fails below the floor too |
| Software bill of materials | [uv export](https://docs.astral.sh/uv/reference/cli/#uv-export) | fixed | `./run.sh sbom`, CycloneDX 1.5 from the lock file, no network |
| Local pre-commit hooks | [pre-commit-hooks](https://github.com/pre-commit/pre-commit-hooks) | fixed | private keys, large files, merge markers, case clashes, YAML, TOML, JSON and line endings; revisions pinned by commit |
| Editor and line-ending settings | [EditorConfig](https://editorconfig.org/), [gitattributes](https://git-scm.com/docs/gitattributes) | fixed | `.editorconfig` and `.gitattributes` (LF, binary types, generated files) |
| Community health files | [GitHub community health files](https://docs.github.com/en/communities/setting-up-your-project-for-healthy-contributions/creating-a-default-community-health-file) | present | license, security policy, contributing guide, code of conduct, citation, issue and pull request templates; a test keeps them |
| No secrets in git | [OWASP Secrets Management](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html) | fixed | a test scans tracked files for keys and tokens and keeps `.env.example` secret values empty |
| Configuration in the environment | [Twelve-Factor config](https://12factor.net/config) | present | `KG_*` settings validated at start, `.env` ignored by git |
| Structured logs without secrets | [OWASP Logging](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) | present | JSON lines with request ids; secrets never logged |
| Authentication and token checks | [OWASP API Top 10 2023](https://owasp.org/API-Security/editions/2023/en/0x11-t10/), [RFC 8725](https://www.rfc-editor.org/rfc/rfc8725) | present | algorithm allow list, `kid`, `typ`, issuer, audience, expiry and subject required |
| OAuth flows | [RFC 9700](https://www.rfc-editor.org/rfc/rfc9700), [RFC 8252](https://www.rfc-editor.org/rfc/rfc8252) | present | PKCE S256, loopback redirect, no implicit or password grant, refresh token rotation |
| Issuer in the login answer | [RFC 9207](https://www.rfc-editor.org/rfc/rfc9207) | fixed | the `iss` parameter is checked when the server says it sends one |
| Sender-constrained tokens | [RFC 9449 DPoP](https://www.rfc-editor.org/rfc/rfc9449) | not applicable | bearer tokens on loopback in a proof of concept; a deployment with remote clients should add DPoP or mTLS |
| Resource limits on the API | [OWASP API4:2023](https://owasp.org/API-Security/editions/2023/en/0xa4-unrestricted-resource-consumption/) | present | rate limits per user and per failed token, body size limit, concurrency limit, request timeout |
| Security response headers | [OWASP REST Security](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html) | fixed | adds `Content-Security-Policy`, `X-Frame-Options` and, over HTTPS, `Strict-Transport-Security` |
| CORS | [OWASP REST Security](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html) | not applicable | no browser clients, so no CORS headers are sent and browsers deny cross-origin calls |
| Graceful shutdown | [uvicorn settings](https://uvicorn.dev/settings/) | fixed | open requests get 10 seconds to finish on stop |
| Neo4j hardening | [Neo4j security checklist](https://neo4j.com/docs/operations-manual/current/security/checklist/) | fixed | `LOAD CSV` from server files refused; procedures allow-listed, auth on, parameterized Cypher, transaction limits were already there |
| Container hardening | [OWASP Docker Security](https://cheatsheetseries.owasp.org/cheatsheets/Docker_Security_Cheat_Sheet.html) | partial | every capability dropped for Neo4j, Keycloak and Jaeger; Jaeger read-only; PostgreSQL keeps its capabilities and Neo4j and Keycloak keep a writable root filesystem because their start scripts need them |
| Signed images and attestations | [OpenSSF Scorecard](https://github.com/ossf/scorecard/blob/main/docs/checks.md) | not applicable | no registry, and the light CI job builds no images; images are pinned by digest |
| Branch protection, code review and signed releases | [OpenSSF Scorecard](https://github.com/ossf/scorecard/blob/main/docs/checks.md) | not applicable | repository settings for a team; one maintainer. Releases are tagged on GitHub from v1.3.0, not signed |
| Fuzzing | [OpenSSF Scorecard](https://github.com/ossf/scorecard/blob/main/docs/checks.md) | partial | the parsers have red-team and malformed-input tests but no fuzzer |
