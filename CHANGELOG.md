# Changelog

All notable changes to this project are listed here. The format follows [Keep a Changelog](https://keepachangelog.com/),
and versions follow [Semantic Versioning](https://semver.org/).

## Unreleased

### Removed

- The light CI job (`.github/workflows/ci.yml`). The checks run locally: `./run.sh check`,
  `./run.sh unit` and the full gate `./run.sh verify`.

### Added

- `./run.sh migrate-demo`: a live change of the ontology, from `RELATED_TO {type: 'located_in'}` to a first-class
  `LOCATED_IN` (ontology `docint/2`), on the sample corpus and Neo4j Community. Baseline golden answers, expand, a
  batched and rerunnable backfill (`CALL ... IN TRANSACTIONS ... ON ERROR CONTINUE REPORT STATUS`) that copies every
  property, dual read, a field-by-field golden comparison and an evidence guard, a version pointer for switch and
  rollback, and contract. Facts now carry `ontology_version`, and the extractors' prompt versions name the ontology.
  See [docs/ontology-migration.md](docs/ontology-migration.md).
- A location question in the golden set: "What is the Orion site located in?" (44 questions).

### Fixed

- The counting queries (`contracts_of`, `contracts_with_product`, `list_type`) sorted rows by name only, so when two
  chunks of one contract tied, the chunk an answer cited could change between runs. They now sort by name and then
  chunk id.

## 1.4.0 - 2026-12-04

### Added

- `./run.sh scan-images`: every Compose image, by its pinned digest, scanned with Trivy 0.77.0 run in Docker (pinned
  by digest, no capabilities), failing on HIGH or CRITICAL findings that have a fix. `deploy/scan/trivyignore.yaml`
  accepts the 42 findings in today's pinned images, each with the fixing version and an expiry of 2027-01-04. A
  separate gate (it needs the network), not part of `verify` or CI.
- HTTPS for the `auth-prod` profile: `./run.sh auth init` makes a local CA and a certificate in `.state/keycloak-tls`
  (ignored by git), Keycloak serves HTTPS only, and the app checks the https issuer against `KG_OIDC_CA_FILE`. The
  integration test runs a throwaway copy with its own CA and checks HTTPS, the CA bundle and that plain HTTP is not
  served. `auth-dev` stays plain HTTP and is labeled development only.
- A least-privilege path for answering: `./run.sh up` creates the Neo4j account `kgpoc_app` (random password in
  `.state/neo4j-app-password`), and `ask`, `docs ask`, `docs search` and `api` use it with `KG_NEO4J_READ_ONLY=1`
  (every query in read access mode, `execute_write` refused) and without the Neo4j or Keycloak administrator secrets in
  their environment. Tests prove the account answers but cannot write, and that Bolt and Browser do not answer on the
  network address. The residual risk on Neo4j Community (no roles) is documented; Enterprise or Aura roles are the full
  fix.
- `./run.sh ollama-test` (opt-in, `KG_OLLAMA_IT=1`, marker `ollama`): the Ollama writer and the `KG_PAGE_VLM` page
  reader against a real local Ollama with pinned small models (`llama3.2:3b`, `qwen2.5vl:3b`, digests checked).
  Skipped with the reason when Ollama or a model is missing; nothing is pulled. 5 passed on the reference Mac.

### Changed

- `./run.sh reset` keeps `.state/keycloak-tls` (the auth-prod certificate); it still deletes the rest of `.state`.
- Test counts and the verify table refreshed: 1646 unit and docs, 59 integration (5 opt-in Ollama tests skipped),
  verify 8 of 8 in 390 s. `scripts/render_snapshots.py` reads a pytest result line with skipped tests.

### Fixed

- Docs from a fresh-clone run: the README lists every port (Keycloak and the integration tests too) and how to run a
  second clone beside the first, says the `local models not ready` warning is expected, clears `KG_USER` and
  `KG_GROUPS` before the signed-in example (a stated user wins over the sign-in), and says where the demo passwords
  are. The reference has the same ports and timings measured from a fresh clone.

## 1.3.0 - 2026-12-04

### Added

- Saved `docs ask-eval` and `docs answer-baseline` runs in `results/eval/` for the sample and one-PDF corpora, linked
  from `docs/answers.md`, whose counts now match them (43 sample questions, not 15; the baseline is 31, 31 and 43 of 43).
- A light CI job (`.github/workflows/ci.yml`): `./run.sh check` and `./run.sh unit` on Linux for pull requests and
  `main`, with no Docker, actions pinned by commit, read-only permissions, and no run for docs-only changes.
  `./run.sh verify` stays the full gate.
- A Keycloak use-case map in `docs/sign-in.md` and the README (light and dark, drawn by
  `scripts/visuals/keycloak_map.py`): four people, the token check, the documents each may read, and why the same
  question ends in a cited answer or in the reply a missing document gets.
- `./run.sh sbom` writes a CycloneDX 1.5 software bill of materials of the runtime packages pinned in `uv.lock`.
- API responses add a `Content-Security-Policy` and `X-Frame-Options` that let nothing load or frame them, and
  `Strict-Transport-Security` over HTTPS; the server finishes requests in flight for 10 s on shutdown; the browser
  login refuses a redirect whose `iss` is not the issuer (RFC 9207 mix-up defense).
- `.editorconfig` and `.gitattributes` (LF everywhere, binary formats marked), read-only pre-commit checks pinned by
  commit (large files, private keys, merge markers, YAML, TOML, JSON, line endings), and a test that no private key,
  signed token or cloud token is committed.
- A plan regression test plans every answer-path query with EXPLAIN; it found two counting queries scanning every
  mention, fixed with the `mention_entity` index and a visibility check split into two indexed EXISTS.
- `docs ask-eval` reports citation precision (ALCE): the share of citations each claim needs, pooled over the run.
- `KG_PAGE_VLM` reads scanned pages with a local vision-language model through Ollama, each line checked against the
  OCR engine (unsupported lines dropped, boxes from OCR) and falling back to OCR when the model fails.
- An optional TLS profile: `./run.sh tls-certs` makes a local CA and certificate, `deploy/tls/compose.tls.yml` requires
  TLS on Bolt, `NEO4J_CA_FILE` checks the server certificate, and `KG_API_TLS_CERT` / `KG_API_TLS_KEY` serve the API
  over HTTPS.
- The API serves `GET /metrics` in the Prometheus text format: requests and durations per route template and status,
  and answers per rung, with nothing about users or questions in the labels.
- `KG_OTEL=otlp` sends spans over OTLP/HTTP (the optional `observability` group), and the `observability` compose
  profile runs Jaeger on 127.0.0.1 to receive and show them.
- `KG_JUDGE_MODEL=hhem` judges faithfulness with Vectara's HHEM-2.1-Open classifier, loaded lazily at a pinned
  revision from the `models` group, falling back to the lexical judge when it cannot be loaded.
- `docs answer-baseline` asks the golden questions with the graph off (vector only, hybrid search) and on, and reports
  how many each answers as expected and their faithfulness, so the value of the graph is measured per corpus.
- `docs ocr-quality` scores the OCR confidence of every stored page with text read from a picture or scan (weighted by
  words), marks the pages below 0.6 for review, and exits 1 with `--strict` when there are any.
- Optional model-written chunk context (contextual retrieval): `KG_CONTEXT_MODEL` asks a local Ollama model during
  ingest for a short note that places each chunk in its document; the note joins the where-am-I line, so full-text and
  vector search both use it. Notes are cached by model, prompt version, document and chunk text. Off by default, which
  leaves the corpus unchanged.
- OpenTelemetry traces and metrics with `KG_OTEL=console`: a `retrieval` span and `gen_ai.retrieval.duration` per
  search, and a CLIENT span per Ollama call with the model, token counts, the inference duration and the token usage
  counters and histograms, named after the GenAI semantic conventions v0.1.0. Question and document text is never
  recorded; the default `off` records nothing.
- Judged faithfulness in `docs ask-eval` and `docs quality`: every claim is judged against the evidence it cites by a
  `FaithfulnessJudge`. The default lexical judge is deterministic and needs no model; `KG_JUDGE_MODEL` uses a local
  Ollama model at temperature 0 with a JSON reply and falls back to the lexical judge when a reply cannot be read.
  `docs ask-eval --min-faithfulness` fails the run below a floor.
- `docs vector-recall` measures recall at k of the vector index against an exhaustive search of the same vectors, and
  `KG_VECTOR_QUANTIZATION` (`binary`, `scalar` or `none`) sets the index quantization explicitly. `docs index` rebuilds
  the index when the setting changes, so a Neo4j upgrade can no longer change it silently.
- `docs/research/knowledge-graph-challenges.md`: the current challenges of a Neo4j knowledge graph in fourteen areas,
  best practice with a source for each, how this POC covers it, and what is genuinely new in 2025-2026.
- `./run.sh deps-audit` checks every package in `uv.lock` (all groups) for known vulnerabilities with a pinned
  pip-audit and exits non-zero when it finds one.
- The HTTP API returns an `X-Request-ID` header on every response (the caller's own id when it is plain, otherwise a
  new one), logs one access line per request with method, path, status and duration, and adds `request_id` to JSON
  log lines written while serving it. Tokens, bodies and questions are never logged.
- `docs acl-refresh --check`: changes nothing, lists the stored documents whose access rules differ from the source,
  and exits with status 1 on drift (0 when in sync), for schedules and monitors. `docs/operations.md` has a cron line.
- Tests for the `auth-prod` profile: static checks of the compose service, database and `run.sh` wiring, and an
  integration test that starts a throwaway copy of the profile (`<project>-authprodtest`, `KEYCLOAK_PROD_TEST_PORT`,
  default 18082) during `./run.sh integration`, checks discovery, a real token, live membership and the database,
  then removes it. The sign-in limits now say plainly that the profile has no TLS.
- README: a second article link, [How Files Become a Knowledge Graph](https://medium.com/gitconnected/how-files-become-a-knowledge-graph-4766e2305418),
  next to [From Business Documents to Cited Answers with Neo4j](https://medium.com/@santosh-shinde/from-business-documents-to-cited-answers-with-neo4j-9836b0273ee3?sk=574443c7f6a7ebbbabdac28da0d38782).
- README: "The whole use case, signed in", one PDF from intake to a permission-scoped cited answer, a group change, a
  rights refresh and the audit trail, and a row for the sign-in walkthrough in the walkthrough table.
- Unmapped principals are reported at intake: with `KG_PRINCIPAL_MAP` set, `docs ingest` warns about every `group:`
  rule that no sign-in group grants and records them in the `ingest` audit event (`unresolved`), the same check
  `docs acl-refresh` makes. Such a document stays closed to that group.
- The audit trail records the groups each question was matched against (`groups`), where a signed-in user's groups
  came from (`membership`: `token` or `live`), and the client in `caller`. `GET /v1/whoami` shows `membership`.
- A leakage suite (`tests/unit/test_leakage.py`): forty seeded random requesters never see a document they may not
  read in answers, related items or search hits; denied documents leave no id, key or title in the full answer; a
  planted public note that says to ignore the access rules opens nothing; and nothing carries over between requests.
- A schedule example for the rights refresh in `docs/operations.md`.

- The sign-in walkthrough (`docs/sign-in-walkthrough.md`): ten steps with real output, saved by
  `scripts/capture_sign_in.sh`, showing four signed-in users getting different answers to the same question, a group
  removal taking effect mid-session, a rights change picked up by `docs acl-refresh`, and the audit trail. The section
  checklist now covers 93 workflow sections.
- Integration tests against a throwaway Keycloak (`tests/integration/test_keycloak.py`, run by `./run.sh
  integration`): real tokens checked against the realm's key set, forged and misdirected tokens refused, browser login
  with PKCE and device login (approved by a scripted browser), refresh token rotation and revocation at sign-out, the
  sync account able to read but not change users, groups or events, and a live removal through the HTTP API. The test
  password client exists only on the throwaway server.
- Keycloak through Docker Compose profiles: `auth-dev` (development mode), `auth-prod` (production mode on PostgreSQL,
  `depends_on` with `service_healthy`) and `auth-test` (a throwaway server under its own compose project and port for the
  integration tests). Images are pinned by digest, ports bind to 127.0.0.1, and every container has a health check and
  resource limits. `./run.sh auth init | up | down | reset | status | logs`.
- The `kgpoc` realm (`deploy/keycloak/kgpoc-realm.json`): demo groups and users, the public `kgpoc-cli` client (device
  code and PKCE, no password grant), and the `kgpoc-sync` service account with only `view-users` and the
  `kc-admin-api` scope. Secrets come from `.env`, which `./run.sh auth init` fills with random values.
- The HTTP API (`./run.sh api`, `kgpoc serve`): `POST /v1/ask`, `POST /v1/search`, `GET /v1/whoami` for callers with
  a Keycloak bearer token, through the same access guard. Tokens are checked on every request; per-user and
  failed-token rate limits, a body limit, a time limit, bounded concurrency, no OpenAPI page, `Cache-Control:
  no-store`. Settings `KG_API_HOST`, `KG_API_PORT`, `KG_API_RATE`, `KG_API_TIMEOUT`, `KG_API_MAX_BODY`,
  `KG_API_CONCURRENCY`.
- `KG_MEMBERSHIP=token | live`: group removals take effect at token expiry (default), or within `KG_MEMBERSHIP_TTL`
  seconds when read live from Keycloak by the `kgpoc-sync` service account (`view-users` only). A disabled account
  is refused, and a failed live read refuses the question.
- `docs acl-refresh [<folder>] [--dry-run] [--by]`: re-reads the source's access rules and updates the stored ones in
  place (a new `set_acl` on every corpus store), audits each change as `acl_change`, and warns about groups no
  sign-in group grants.
- Questions asked as the signed-in user: `KG_AUTH=auto | oidc | stated`. Group paths map exactly to source groups
  (no inheritance), or through a `KG_PRINCIPAL_MAP` file. A typed `--user` still works offline but is labeled
  `stated` with a note on stderr, and `KG_AUTH=oidc` refuses it. The audit trail records who asked (`caller`), as
  whom (`actor`), how it was established (`basis`), and what was withheld by id.
- `kgpoc auth login | whoami | logout` (also `./run.sh auth ...`): device code login by default, or `--browser` for
  the authorization code flow with PKCE on a 127.0.0.1 redirect. Tokens live in the system credential store (the
  macOS Keychain), are renewed before they expire, and are revoked at sign-out. New settings `KG_OIDC_CLIENT` and
  `KG_OIDC_AUDIENCE`.
- Local access-token checks (`kg_poc.auth`): signature against the realm's cached key set (rotation picked up, refresh
  rate limited), a fixed algorithm allowlist, issuer, audience, expiry with 30 seconds of skew, token type and client.
  Forged, misdirected, stale and wrong-kind tokens are refused with a reason that never contains the token.
- Access control on every question. A question carries a requester (a user and groups); a document is readable when
  its stored access rules name one of the requester's groups, the user, or `public`. Everything else is denied:
  an unlabeled document, a question with no requester, and the file-system owner and mode, which are facts and not
  grants. The rules are applied in search (inside the keyword and vector indexes), on every hop of a graph walk, to the
  entities a question can name, to community reports (shown only when every document behind one is readable), to
  tables, to the word statistics, and to every count and list query (bound to the readable document ids). What was
  withheld is written to the audit trail as `access_denied` events with ids only.
- `--user` and `--group` (or `KG_USER` and `KG_GROUPS`) on `docs ask`, `search`, `search-eval`, `ask-eval`, `quality`,
  `canary` and `compare`. Without a requester these stop with exit status 2 and a message.
- `kg_poc.docint.access` (`Requester`, `AccessPolicy`, `AccessGuard`, `Scope`), the `access_denied` audit event, and
  the unit and integration tests `tests/unit/test_access_control.py` and
  `tests/integration/test_access_control_neo4j.py` (walks, communities, tables, counts, search and the audit trail).
- Leiden community detection through Neo4j Graph Data Science (`Neo4jLeidenDetector`, `gds.leiden`, GDS 2026.10.2 in
  the pinned image). `docker-compose.yml` enables the bundled Community edition (nothing is downloaded). A missing or
  too old library stops the build with a message that says how to enable it; there is no silent fallback.
- `KG_COMMUNITIES` (`auto`, `leiden`, `louvain`). The memory backend, and `louvain` on Neo4j, use the plain-Python
  Louvain detector, kept as the offline fallback behind the same `CommunityDetector` port.
- `KG_SPEND_CAP`: a limit in US dollars. `docs ingest` and `docs reingest` estimate their cost before any work starts (pages
  to read times the measured cost per 1,000 pages) and stop with exit status 3 and a clear message when it is over
  the cap; nothing is read, written or audited as a run. With no earlier ingest there is nothing to estimate from, so the
  first run goes ahead. Code: `kg_poc.docint.ops.spend` (`SpendGuard`, `FilePageCounter`, `AuditedCostRate`).

- `docs/design-mapping.md`: a table that maps the seven steps of the production design to the POC stages, with what
  is partial and what is out of scope.

- The red-team set is data (`data/docint/redteam/cases.json`, 86 cases): prompt injection, access-control bypass,
  hidden content, personal-data exfiltration and hostile queries. `tests/unit/test_red_team.py` runs every case.
- The golden questions for documents grow from 15 to 43 (`data/docint/gold/answers.json`): dated versions, tables,
  declines, an injection, and questions asked as named people (`as`) with words that must not leak (`excludes`).
  `tests/unit/test_golden_set.py` runs them in memory and `tests/integration/test_golden_neo4j.py` on Neo4j.
- Local models behind the existing ports, with the offline versions kept as fallbacks. `./run.sh models` installs the
  `models` dependency group (sentence-transformers, spaCy; locked in `uv.lock`) and downloads pinned model files
  (`sentence-transformers/all-MiniLM-L6-v2`, `cross-encoder/ms-marco-MiniLM-L6-v2`, about 190 MB, into `.models/`);
  `./run.sh models status` and `./run.sh models test` check and test them. `SentenceTransformerEmbedder`
  (384 dimensions), `CrossEncoderReranker` and `SpacyNameDetector` (person names, `[name]`) load on first use.
  `KG_MODELS` (`auto`, `local`, `offline`) and `KG_MODELS_DIR` choose; `auto` uses the models when they are
  installed and downloaded and warns once when it falls back, `local` stops with the command to run.
  Code: `kg_poc.adapters.docint.local_models`, `kg_poc.wiring.docint_models` (`ModelKit`).
- A vector search against an index of another size (a changed embedding model whose chunks were not embedded again)
  stops with a message that says to run `docs index`, instead of searching vectors of another size.
- Tests: `tests/unit/test_local_models.py` (fakes, no model loads), `tests/unit/test_real_models.py` (marked `models`,
  skipped when the models are missing) and a Neo4j test for the index size. `./run.sh models test` also runs the golden
  questions and the red-team set on the real models; they pass with the same thresholds.

### Fixed

- A fresh clone passes `./run.sh check` and `./run.sh unit` with only the development group: mypy no longer needs
  `transformers` or the tracing exporter installed, the test client uses `httpx2` (plain `httpx` raised a deprecation
  warning, which is an error), and the docs may name `.models/` before `./run.sh models` creates it.
- Text chunks read by OCR now keep the confidence of their blocks. Only tables, figures and forms kept it before, so
  an answer citing a weak scan did not warn that the page was read from a picture.
- With `KG_MODELS=auto` and the local models installed, a question against an index built offline (256 numbers per
  vector, the local model gives 384) failed with HTTP 500 from the API, even for a reader who may see nothing.
  Questions are now embedded with the model named on the indexed chunks (`IndexMatchedEmbedder`), so an offline index
  keeps working until `docs index` embeds it again; a reader with no readable document never reaches an index; and a
  remaining setup problem is HTTP 503 with the command to run instead of 500.
- The backup restore example in `docs/operations.md` now uses `backups/neo4j-data-<timestamp>.tar.gz`, the same
  pattern as `./run.sh backup`, instead of a dated archive that is no longer kept. Changelog version headings stay
  as text; the compare and tag footer links were removed so they would not point at tags that are no longer on the
  repository.
- Saved numbers refreshed from the runs of 2026-12-02 (IST): the README badges, the test summary picture, the verify
  table and the test layer table in `docs/reference.md`, and the results in `docs/overview.md` (1463 unit and docs
  tests, 46 integration tests, coverage 95% and 97%).
- Docs that had fallen behind the sign-in work: `docs/protection.md` still said who is asking comes only from typed
  names and that rights change only on re-ingest; `docs/architecture.md` and the project layout in `docs/reference.md`
  left out `auth/`, `api/`, `adapters/auth/`, the sign-in commands, `deploy/keycloak/` and the Keycloak profiles;
  `docs/graph-views.md` counted 83 workflow sections instead of 93; a troubleshooting row quoted a credential store
  message the code does not print.
- An OCR engine that runs past its time limit (Tesseract 120 seconds, Apple Vision 300 seconds to compile its helper
  or to read a page) no longer stops the ingest with an unhandled error. It counts as unavailable: the picture is
  kept, a warning names the page, and the page goes to the review queue.
- The HTTP API answers a request with no bearer token with the reason `no token` and a challenge without an error
  code (RFC 6750), instead of `missing claim`.
- Hidden text (hidden HTML elements, comments, notes) could share a chunk with visible text, which made it
  searchable and answerable. Hidden and visible text now never share a chunk, and the overlap sentence never carries
  hidden text into a visible chunk.
- A question about Widget-Z read the row of Widget-X. A table row now matches only when the question names the
  letters and digits that tell one product from another.
- `docs compare` keyed answers by question and date only, so the same question asked as two people collided. The
  person is now part of the key.
- The router sends questions about a tax id or a category to the table.

### Changed

- The procurement demo user is now `santosh` (display name Santosh, same `/procurement` group and rights);
  it was `priya`. The realm file, tests, sign-in snapshots, figures and docs use the new name.
- The made-up vendor contact in the sample documents is now Santosh Shinde (santosh.shinde@acme.example); it
  was Priya Nair. The sample PDFs, Word file and bundle were rebuilt by their generators, and the flow and one-PDF
  captures, Browser screenshots and guides were taken again.
- Containers drop every Linux capability (Neo4j, Keycloak, Jaeger), Jaeger runs read-only with a CPU limit, the
  Keycloak database has a CPU limit, and Neo4j refuses `LOAD CSV` from server files, following the Neo4j security
  checklist.
- Stricter gates: the unit coverage floor is 95% (was 90%); pytest runs in strict mode and turns every warning into
  a failure (it found two test servers that were never closed and duplicate test ids); ruff adds the blind-except,
  pathlib, timezone, logging, async, FastAPI, dead-code, builtin-shadowing and import rules; the build backend and
  the optional `models` group have upper bounds like the runtime dependencies.
- The docs cover every new piece: the project reference lists every command (sign-in, the API with `GET /metrics`,
  `deps-audit`, `docs answer-baseline`, `docs ocr-quality`, `docs vector-recall`, `docs acl-refresh`) and how to turn
  on each optional extra; troubleshooting covers the HHEM and vision models, tracing, TLS certificates and a machine
  that sleeps mid-run; the production pages no longer call TLS and metrics missing; a docs test checks that every page
  under docs/, subfolders included, is reachable from the docs index.
- Search traces through a small `RetrievalTracer` port (no tracing by default) and the wiring passes `Telemetry`, so
  the search core no longer imports OpenTelemetry; the architecture test now forbids it in every core package.
- Named faithfulness judges are registered in `NAMED_JUDGES`, like the OCR engines in `OCR_ENGINES`. The Ollama and
  HHEM judges, like the lexical one, never support a claim with no evidence, and skip the model call for it.
- Shared contract tests run every faithfulness judge and every OCR engine (the page reader included) through the same
  checks, with their models answering, missing or failing.
- Neo4j now stops a runaway transaction on the server: a 300 s transaction timeout, 256 MB of heap per transaction
  and 384 MB for all running transactions together (`docker-compose.yml`, see docs/operations.md).
- `docs index` writes vectors to Neo4j 1,000 per transaction instead of all in one, so memory per transaction stays
  bounded on a large corpus.
- Sign-in and API internals, behavior unchanged: one function (`auth.resolve.current_requester`) turns a checked
  identity and its current groups into a requester for both the command line and the API; setup problems become 503
  through one API exception handler (on every route) instead of inside the request runner; the API is wired in
  `wiring/api.py` instead of the `serve` command; group freshness is typed (`token` or `live`); an unused helper
  (`current_groups`) is removed.
- Personal-data masking looks for names in prose and in table columns or form fields whose header says they hold
  people, never in other table cells, and a table's summary text is masked from its cells, so each value is counted once.
  `PatternRedactor` takes the name detectors as a second argument, `redactor_for(settings, names)` passes them in.
- Communities are grouped with Leiden instead of Louvain on the Neo4j backend. Leiden splits any group that is not
  internally connected. The projection lives only in memory for the run and is dropped again.
- The sample manifests carry access rules: the contracts and the vendor data name `procurement`, `legal`, `risk` and
  `finance`, and the procurement policy is `public`. The capture scripts run as a user in all four groups.
- The documents that print the source's access rules no longer say they are "not enforced".
- `docs/design-mapping.md` marks Step 3 as built with the local models and lists personal-data masking with name
  detection; `docs/protection.md` says that the appliance sample behind the top-level `ask` has no access lists and
  runs outside the access layer. The saved walkthrough outputs and Neo4j Browser pictures were captured again end to
  end on the final code.
- The documents were checked against the code after the access-control, Leiden, spend-cap, local-model and red-team
  changes. Stale statements were corrected: access rules described as "never enforced" or out of scope, the hashing
  embedder and the word-overlap re-ranker described as the only ones, names described as never masked, and old test
  counts (now 1,286 unit and 39 integration). `KG_USER`, `KG_GROUPS` and `KG_TEST_MODELS` are in the configuration
  reference and `.env.example`, `./run.sh models` is in the CLI reference and the project reference, `./run.sh help`
  says how to name the requester, the docs index describes `running.md` and `operations.md` correctly, the project
  layout lists `docint/` and the new pages, and the troubleshooting page lists the new messages. British spellings
  (`grey`, `colour`, `neighbour`, `Behaviour`) became American, including one Cypher column name in the one-PDF sample.
- `scripts/render_snapshots.py` reads a test summary line that also counts deselected tests.

## 1.2.3 - 2026-12-01

Gap-review release: the command line moved into a package, `run.sh` and the command line agree on exit codes, every
Neo4j Browser picture has a light and a dark version, and the workflow checklist now covers 83 sections. No change to
what the commands compute; the only behavior change is that exit code.

### Added

- Light and dark Neo4j Browser pictures for the release walkthrough (11 views) and for the appliance sample in the
  overview. Each comes from a Cypher file in `examples/walkthrough/queries/`, is drawn with the release style
  (`examples/neo4j-browser/release.grass` and `release-schema.grass`) and has the counts of what it draws beside it.
  The views guide gains the release legend and a table of these views.
- Light and dark versions of the four images on the one-PDF page: the input pages and the three result tables
  (keyword, vector and expansion).
- The workflow checklist covers 22 more sections, 83 in all: the 11 steps of the release walkthrough, the 9 steps of the
  document walkthrough, the README release section and the stage checklist. Each has In and Out, previous and next
  links, limits, and a graph view, a link to the section that shows it, or one line saying it is not applicable. The
  document walkthrough shows the counts of its Browser views.
- `python -m kg_poc.cli` keeps working after the move into a package, and two architecture tests guard it.
- Private vulnerability reporting is on for the repository. `SECURITY.md`, `CODE_OF_CONDUCT.md` and the issue chooser
  point to GitHub's private report page, with a public issue as the fallback.
- `scripts/view_counts.py` prints `Rows returned` for a table view.

### Changed

- The command line modules moved into one package, `kg_poc/cli/` (`args`, `docs`, `failure`, `ops` and `release` next
  to `__init__`). Public commands and imports are unchanged; nothing else imports the package's internals.
- `./run.sh` help lists every `docs` action, including `search-eval` and `gap-close`. When Neo4j is stopped,
  `./run.sh` now exits with status 2, as the command line does; tests assert both.
- The pypdf logger is held at ERROR so a normal ingest is quiet; `--log-level DEBUG` brings it back.
- `InMemoryDocStore.reset_all` assigns fresh stores, so a reset is a real reset.
- Stale README pointers and test strings were corrected, and the docs say how the schema view is reset and that the
  demo volume is shared by every clone of the repository (set `COMPOSE_PROJECT_NAME` to keep one apart).
- The walkthrough's duplicate rollback screenshot was retired; the rollback step reuses the "before" picture with its
  own counts.

### Removed

- Dead code: `run_ops`, `OntologyClass.id_kinds` and the positional arguments that fed it.
- The unthemed Neo4j Browser pictures of the walkthrough and the overview, and `scripts/capture_neo4j_browser.py`.

### Documentation

- Stated that the workflow has 83 sections: the seven README stages, the docs index, seven stage guides, 33 step
  guides, 13 one-PDF stages, 11 walkthrough steps, nine document walkthrough steps, the README release section and the
  stage checklist.


## 1.2.2 - 2026-11-30

Documentation release: every workflow section now shows the part of the graph it inserts or reads, as Neo4j Browser draws
it. No change to the code that runs.

### Added

- A picture of the inserted graph, with the Cypher query that draws it and a count of its nodes and relationships, for
  every stage that writes to Neo4j or reads from it: the whole graph, the schema, the document map, the chunks that carry
  a vector, the entities in their chunks, the entity network, the merged mentions, the communities, the keyword, vector
  and hybrid hits, the citation path, the document versions and the before and after of an update and a delete. A stage
  that never touches the graph says so in one line.
- A views guide (`docs/graph-views.md`) with the legend, the steps to open each view in Neo4j Browser and an index of all
  views, and two Browser style files (`examples/neo4j-browser/`) written from one style table
  (`scripts/browser_style.py`) so every picture uses the same colors.
- Every workflow section is complete: In and Out, command, real output, light and dark diagram, graph view, limits and
  previous and next links, in the README stages, the seven flow stage guides, the 33 step guides and the 13 one-PDF
  stages. `scripts/section_checklist.py` prints the checklist and a test enforces it.
- `scripts/view_counts.py` counts what a view draws from the same Cypher.

### Changed

- All Neo4j Browser screenshots were taken again with one fixed window, 2x scale, a settled layout, the graph cropped
  with no Browser chrome, readable captions and a light and a dark version.
- The resolve figure now shows the five resolution layers: exact name, strong id, candidate pairs, a judge and a review
  queue.

## 1.2.1 - 2026-11-30

Documentation and saved-output refresh for 1.2.0. No change to the code that runs.

### Added

- The workflow documents are easier to enter and to follow: a table that maps the seven stages of the flow to the
  thirteen stages of the one-PDF page (in the README, the docs index, the flow index and the one-PDF page, with the
  command and the output of each); a "before you start" list, a table of every format traced end to end and a short
  list of terms in the flow index; and, for each of the thirteen one-PDF stages, an In and Out line, previous and next
  links, a link to its flow guide and a limits note where one was missing.
- The first and last step guides link back to the flow overview and on to the one-PDF page.
- The glossary opens with the workflow's own terms (stage, box, journey stage, capture).

### Changed

- Every saved output, snapshot and figure was captured again from 1.2.0: the test counts and coverage in the badge,
  the test-summary figure, the real-output tour and the verify table (1099 unit tests, 28 integration tests), the
  walkthrough, flow and one-PDF captures, the findings tables and the Neo4j Browser screenshots. Only timings, ids and
  timestamps differ from the earlier capture.
- The social preview now says "Cited answers from a Neo4j graph and document passages, released like software."

## 1.2.0 - 2026-11-30

### Added

- **A workflow-first README.** The README now follows the end-to-end workflow: the approach, the stage map and the
  thirteen-step journey, then each of the seven stages with its light and dark diagram, one line and a link to its
  guide, then the release workflow. The long material moved to `docs/overview.md` and `docs/reference.md`, and
  `docs/README.md` is a map of the workflow with what each walkthrough is for and an index of every diagram.
- `scripts/README.md`: the naming rules, a table of every script group and the shell conventions.
- An `IngestService` (`docint/ops/ingest.py`) and an ordered failure table (`cli_failure.py`) for the CLI.
- `docint/ports.py` splits the document store into `DocReader`, `DocWriter` and `DocInspector`; `DocStore` is their
  combination.

- **One PDF, from the file to a cited answer** (`docs/one-pdf-journey.md`): one four-page sample PDF (`examples/one-pdf/`)
  with headings, a list, a table, a chart picture, captions, a footnote, a link, two columns, an equation, a vector chart
  and a scanned page, followed through thirteen stages: input, scan, parse, chunk, embed, extract, resolve, load into
  Neo4j (constraints, indexes, schema), present, retrieve (keyword, vector, hybrid, re-rank, graph expansion), answer with
  page and chunk citations, evaluate (entity, search and answer checks, one failing on purpose), and re-run, update to a
  second version and remove. Each stage has a code-made diagram in light and dark; the Neo4j Browser screenshots each come
  with the Cypher that makes them. A content-type coverage table says what is handled, partly handled and not handled.
  Written from real output by `scripts/capture_one_pdf.sh` and `scripts/sync_one_pdf.py`; new probe commands `intake`,
  `links` and `ocr --page` (`scripts/flow_probe.py`) and `cite` and `by-type` (`scripts/one_pdf_probe.py`).
- A docs index (`docs/README.md`), a configuration reference with every environment variable, a troubleshooting page,
  a glossary of the project's terms, and a code-structure page that shows which package implements
  which stage. Tests check that the index links every page, that every relative link and anchor resolves, and that the
  configuration page names every variable the code reads.
- Google-style docstrings on every module, class, method and function in `src/`, enforced by ruff (`D` rules with the
  `google` convention). Tests and scripts are exempt.

- **Step guides**: each of the 33 boxes of the seven stages has its own page, `docs/flow/<stage>/NN-<step>.md`, with its
  purpose, a diagram, the real input, the exact command, the real output, what to notice, where the proof program
  stops, and the proof. Pages are written by `scripts/flow_steps.py` from the saved outputs, so they cannot drift. New
  samples: one file per format and a one-page PDF with an equation, a table, a chart picture and form fields. New probe
  commands: `peek` and `detect`; `blocks` now marks hidden content. New figures: one per step, with its box lit.
- `docs/production-readiness.md`: what is production-grade today, what a deployment would swap (embedder, vision model,
  Neo4j edition and clustering, secrets, ClamAV signatures, observability), and a checklist with honest statuses.
- `KG_OLLAMA_TIMEOUT` and `KG_OLLAMA_RETRIES`: model-service calls have a configurable time limit and bounded retries
  (no connection, timeout, HTTP 429 and 5xx); a rejected request is never repeated.
- `scripts/restore_drill.sh` and a recorded run: backup, change, restore, and a check that the change is gone.

### Changed

- The docs describe the project on its own terms. The old coverage page and its test are removed, the box-by-box
  checklist stays as `docs/stage-checklist.md`, the glossary is a plain glossary of the project's terms, and
  docstrings, help text and the README no longer point at outside writing.

- The Neo4j container runs as its own unprivileged user from the first process (`user: "7474:7474"`).
- The Neo4j password is no longer part of the text form of the settings.
- The runtime dependency `pillow` has an upper bound (`<14`); `uv.lock` is unchanged except for that bound.
- The captured outputs and snapshots in the flow guides and the walkthrough were refreshed from a new run. Only
  timestamps, ids and timings differ from the 1.1.0 capture.
- Test counts and coverage in the README come from a new `./run.sh verify`.
- The project title and description are plain and consistent across the repository and its metadata.
- Document-intelligence I/O (Ollama, ClamAV, converters, Tesseract, Apple Vision) moved from `docint/` into
  `adapters/docint/`; the document layer is now required in the composition root and a test keeps the core free of
  adapter imports.
- The release, docs, graph and ops commands dispatch through handler tables instead of long if-chains; the answer
  composer and the integrity rules are tables too. Behavior is unchanged.
- `Settings` choices (backend, log level and format, read guard, OCR engine, malware scanner, PII mode) are `Literal`
  types and the allowed values come from them.
- `scripts/visuals/diagrams.py` is a short registry over one module per set of figures; the docs tests moved to
  `tests/docs/`; the one-PDF figures moved to `docs/images/one-pdf/`.

## 1.1.0 - 2026-11-30

The document-intelligence layer: the same Neo4j now also answers questions about business documents (contracts, vendor
reviews, PDFs with tables, charts and scanned pages), with every claim cited and every unsupported question declined.

### Added

- **Seven-stage architecture**: business sources, intake, content extraction, understanding, graph building,
  knowledge stores, and use and operate, with a stage checklist that a test keeps in step with the code
  ([#25](https://github.com/santoshshinde2012/kg-neo4j-poc/pull/25)).
- **File types and readers**: text, Markdown, CSV, TSV, JSON, XML, HTML, RTF, DOCX, PPTX, XLSX, ODT, EPUB, PDF (text,
  tables, forms, pictures, scanned pages), images and ZIP archives. Legacy DOC, XLS and PPT are converted with
  LibreOffice (or textutil for DOC) ([#16](https://github.com/santoshshinde2012/kg-neo4j-poc/pull/16),
  [#17](https://github.com/santoshshinde2012/kg-neo4j-poc/pull/17), [#18](https://github.com/santoshshinde2012/kg-neo4j-poc/pull/18)).
- **OCR and vision**: Apple Vision and Tesseract behind one port, an optional local vision model for charts, and chart
  data read from Office files and from pictures.
- **Intake protection**: true-type detection, a malware scanner port (ClamAV when it can scan), password checks, source
  access rules captured as metadata, and personal-data masking before any index ([#22](https://github.com/santoshshinde2012/kg-neo4j-poc/pull/22)).
- **Chunking and search**: chunks with a where-am-I line, a vector index, a keyword index, rank fusion and re-ranking
  ([#20](https://github.com/santoshshinde2012/kg-neo4j-poc/pull/20)).
- **Entity graph**: a small ontology, checked extraction, mentions, five-layer entity resolution with undoable SAME_AS
  links, a review queue and REFERS_TO links ([#19](https://github.com/santoshshinde2012/kg-neo4j-poc/pull/19)).
- **Communities** with reports for big-picture questions ([#24](https://github.com/santoshshinde2012/kg-neo4j-poc/pull/24)).
- **Answering**: a router with five paths, guarded read-only text-to-Cypher, conflict and ambiguity handling, and the
  answer ladder (ANSWER, ANSWER WITH A WARNING, PARTIAL ANSWER, COULD NOT ANSWER) ([#21](https://github.com/santoshshinde2012/kg-neo4j-poc/pull/21)).
- **Operations**: audit trail, gap log, feedback, metrics, canary questions, golden-set comparison, document deletion,
  prompt-injection flags and re-ingest of only what changed ([#23](https://github.com/santoshshinde2012/kg-neo4j-poc/pull/23)).
- **Documentation**: seven flow guides, the document walkthrough, a generated CLI reference, rollout phases and gates,
  the 17-decision register, infrastructure and cost notes, an OWASP mapping and a red-team test
  ([#26](https://github.com/santoshshinde2012/kg-neo4j-poc/pull/26), [#32](https://github.com/santoshshinde2012/kg-neo4j-poc/pull/32)).
- Real-tool tests for Tesseract, ClamAV and LibreOffice that skip when a tool is missing.

### Changed

- The whole code base was split by responsibility: answering, ingest, release, composition, CLI, document intake and the
  graph service each have small collaborators behind ports ([#28](https://github.com/santoshshinde2012/kg-neo4j-poc/pull/28),
  [#29](https://github.com/santoshshinde2012/kg-neo4j-poc/pull/29), [#30](https://github.com/santoshshinde2012/kg-neo4j-poc/pull/30),
  [#31](https://github.com/santoshshinde2012/kg-neo4j-poc/pull/31)).
- Extractor quality: a vocabulary gazetteer, a supplier cue, a risk-register rule and attribute questions
  ([#27](https://github.com/santoshshinde2012/kg-neo4j-poc/pull/27)).
- OCR `auto` prefers Apple Vision, then Tesseract. Tests no longer depend on which tools are installed.
- `KG_OLLAMA_URL` must be an http or https address.

### Fixed

- `reingest --prune` now removes a vanished archive, and does not rebuild the graph when nothing is left.
- `TesseractOcr(binary="")` no longer falls back to the PATH.
- `KG_MALWARE_SCANNER=auto` falls back to the signature check when ClamAV has no signature database.
- Figures that still said vector search was unused and listed OCR and time validity as missing.

### Known limits

- Access control is out of scope here (not built here).
- Leiden needs the Graph Data Science library, so communities use Louvain.
- The official ClamAV signatures are not bundled; run `freshclam`. Detection is tested with a one-line signature database.
- Handwriting, vector charts and equations in PDF files are not read.
- Rollout thresholds and the decision register are proposals, not measurements on real company data.

## 1.0.0 - 2026-11-29

First release: a Neo4j graph plus manual passages answering appliance-manual questions with checked evidence, released
like software with six gates, a one-transaction switch and a one-command rollback.

