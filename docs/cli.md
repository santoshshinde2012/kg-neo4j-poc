# CLI reference

Every command the proof of concept has, with its arguments. `./run.sh` is the entry point: it starts Neo4j when a
command needs it and then calls the Python command line (`kgpoc`). This page is generated from the argument parser, and
`tests/docs/test_docs_accuracy.py` checks that every command in a bash block of the docs parses.

## Global options and exit status

| Option | Meaning |
|---|---|
| `--offline` | use in-memory stores, no Neo4j; state lasts one command |
| `--log-level` | stderr log level, one of DEBUG, INFO, WARNING, ERROR (default: `KG_LOG_LEVEL` or WARNING) |

| Exit status | Meaning |
|---|---|
| 0 | success |
| 1 | a check, release or evaluation failed, or the work itself failed |
| 2 | bad arguments, invalid settings, Neo4j unreachable, or sign-in needed or refused |
| 3 | the estimated cost is over `KG_SPEND_CAP`; the run stopped before it started and nothing was read or written |
| 130 | interrupted |

Settings come from `.env` and the environment; the [configuration reference](configuration.md) lists each one.

## First slice: appliance manuals and releases

| Command | Arguments | What it does |
|---|---|---|
| `uv run kgpoc schema` | none | create constraints and indexes |
| `uv run kgpoc reset` | none | delete every POC node and file-store passage (dedicated POC database only) |
| `./run.sh seed` | `[<dataset>]` | build, validate and activate a dataset (default: v1) |
| `./run.sh ingest-report` | `[<dataset>]` | dry run: read a dataset and show what would be published or held |
| `./run.sh ask` | `<question>`, `--region`, `--accessory`, `--cook-time`, `--release`, `--json`, `--trace` | ask a question against the active (or a pinned) release |
| `./run.sh health` | `--json` | readiness: server, database, schema, active release (exit 1 if not ready) |
| `./run.sh demo` | none | reset, seed v1, ask the sample questions, then exercise the release protocol |

Two of these have no `./run.sh` form: `./run.sh up` runs `schema` itself, and `./run.sh reset` is the
container-level reset in the table further down (it deletes the whole volume).

Release actions:

| Command | Arguments | What it does |
|---|---|---|
| `./run.sh release build` | `<dataset>`, `--fault`, `--switch` | build and validate a candidate beside the live release |
| `./run.sh release list` | none | every release with its status |
| `./run.sh release history` | none | the log of builds, validations, switches and rollbacks |
| `./run.sh release active` | none | the release that readers see now |
| `./run.sh release switch` | `<release_id>` | point readers at a validated release (one write; readers that pinned the old one keep it) |
| `./run.sh release rollback` | none | switch back to the release that was active before |
| `./run.sh release discard` | `<release_id>` | delete a release's artifacts (the active release cannot be discarded) |

## Document corpus: `docs`

| Command | Arguments | What it does |
|---|---|---|
| `./run.sh docs ingest` | `[<folder>]` | read a folder (default: data/docint/corpus), build sections and chunks, store them |
| `./run.sh docs show` | `--as-of`, `--doc` | list documents, or one document's chunks with their where-am-I lines |
| `./run.sh docs check` | none | integrity rules for the stored corpus (exit 1 if one is broken) |
| `./run.sh docs index` | none | embed the stored chunks and fill the vector index (saves the model name per chunk) |
| `./run.sh docs search` | `<query>`, `--mode {keyword,vector,hybrid,rerank}`, `--limit`, `--as-of`, `--user`, `--group` | find chunks: keyword, vector, hybrid (rank fusion) or rerank (default) |
| `./run.sh docs answer-baseline` | `[<questions>]`, `--user`, `--group` | the golden questions with the graph off (vector only, hybrid search) and on, path not checked: how many each answers as expected, and their faithfulness |
| `./run.sh docs ocr-quality` | `--below R`, `--strict` | OCR confidence per stored page (weighted by words) for text read from pictures and scans; pages below `--below` (default 0.6) are marked for review, and `--strict` exits 1 when there are any |
| `./run.sh docs vector-recall` | `[<questions>]`, `--k N`, `--min R` | recall at k of the vector index against an exhaustive search; exit 1 when the mean is below `--min` (default 0.9) |
| `./run.sh docs search-eval` | `[<questions>]`, `--user`, `--group` | the same questions with and without the where-am-I line, in every mode |
| `./run.sh docs redact` | `<text>` | show what personal-data masking does to a text (nothing is stored) |
| `./run.sh docs ask` | `<question>`, `--as-of`, `--json`, `--user`, `--group` | answer a question from the stored corpus, with sources and a rung label |
| `./run.sh docs ask-eval` | `[<questions>]`, `--min-faithfulness`, `--user`, `--group` | run the golden questions (including ones with no answer) and score them, with the faithfulness of their claims (exit 1 below `--min-faithfulness` when given). A question may name the person it is asked as (`as`) and words that must not appear anywhere in the answer or its sources (`excludes`) |
| `./run.sh docs audit` | `--action` | the audit trail: who asked, ingested, deleted or decided, and when |
| `./run.sh docs gaps` | `--days`, `--all` | questions the system could not answer, with the reason; the weekly review |
| `./run.sh docs gap-close` | `<gap_id>` | close a gap entry once the missing document was added or the question fixed |
| `./run.sh docs report` | `<answer_id>`, `[<note>]` | one tap: tell the system an answer was wrong or missing |
| `./run.sh docs feedback` | `<answer_id>`, `{up|down}` | a thumb on an answer (a thumbs down also opens a gap entry) |
| `./run.sh docs metrics` | none | parse failures, freshness, answer shares, thumbs, cost per 1,000 pages, p95, graph health |
| `./run.sh docs quality` | `[<questions>]`, `--user`, `--group` | faithfulness, context precision, context recall and answer relevance |
| `./run.sh docs canary` | `[<questions>]`, `--user`, `--group` | ask the canary questions; exits 1 when one fails |
| `./run.sh docs compare` | `[<questions>]`, `--accept`, `--user`, `--group` | run the golden set and compare with the last good run; exits 1 on a regression |
| `./run.sh docs reingest` | `[<folder>]`, `--dry-run`, `--prune` | read only new or changed files, then rebuild the graph, communities and search index |
| `./run.sh docs acl-refresh` | `[<folder>]`, `--dry-run`, `--check`, `--by` | read the access rules from the source again and update the stored ones without re-reading the text; every change goes to the audit trail (`acl_change`) and the next question uses it. `--check` changes nothing and exits with status 1 when the stored rules differ from the source (drift), 0 when they match |
| `./run.sh docs delete` | `<doc_id>`, `--by` | delete one document and everything only it supported |

Entity graph (`docs graph`):

| Command | Arguments | What it does |
|---|---|---|
| `./run.sh docs graph build` | none | extract, check and resolve entities, link references, store the graph |
| `./run.sh docs graph show` | `--name` | entity counts, merges and open questions; or one entity with its facts |
| `./run.sh docs graph communities` | `--refresh`, `--full` | the communities and their reports (what whole-collection questions use) |
| `./run.sh docs graph review` | none | entity pairs the judge could not decide |
| `./run.sh docs graph decide` | `<pair>`, `{same|different}` | answer a review question; the answer is kept across rebuilds |
| `./run.sh docs graph undo` | `<same_as>` | take back a merge (neither entity was ever deleted) |
| `./run.sh docs graph check` | none | integrity rules for the entity graph; --prune is 'docs graph prune' |
| `./run.sh docs graph eval` | `[<gold>]` | precision and recall per class against the marked sample (exit 1 below the floor) |
| `./run.sh docs graph prune` | none | remove mentions, entities and facts whose evidence chunk is gone |

## Sign-in: `auth`

These commands need no database. Tokens go to the system credential store (the macOS Keychain) and are never printed.
See [sign-in](sign-in.md).

| Command | Arguments | What it does |
|---|---|---|
| `./run.sh auth login` | `--browser` | sign in: device code by default (open the page, check the code, approve); `--browser` uses this machine's browser with PKCE and a 127.0.0.1 redirect |
| `./run.sh auth whoami` | `--json` | the signed-in user and groups, read from an access token checked like any other (renewed when it is about to expire) |
| `./run.sh auth logout` | none | end the session at Keycloak and remove the tokens from the credential store |

`uv run kgpoc auth login`, `uv run kgpoc auth whoami` and `uv run kgpoc auth logout` are the same commands.

## HTTP API: `serve`

| Command | Arguments | What it does |
|---|---|---|
| `./run.sh api` | `--host`, `--port` | run the HTTP API (`uv run kgpoc serve`): `POST /v1/ask`, `POST /v1/search`, `GET /v1/whoami` with a Keycloak bearer token, and `GET /healthz` and `GET /metrics`. Needs Neo4j and Keycloak |

`uv run kgpoc serve` is the same command.

## Wrapper commands that are not in the Python command line

These are shell steps in `./run.sh`; run `./run.sh help` for the one-line text of each.

| Command | What it does |
|---|---|
| `./run.sh up` | start Neo4j, wait for the health check, create constraints and indexes |
| `./run.sh down` | stop the containers and keep the demo volume |
| `./run.sh reset` | stop the containers and delete the demo volume and `.state/` (except the auth-prod certificate in `.state/keycloak-tls`) |
| `./run.sh status` | container health and the release list |
| `./run.sh logs` | follow the Neo4j log |
| `./run.sh offline-demo` | the same walkthrough on in-memory adapters (no Docker) |
| `./run.sh check` | ruff lint, ruff format check, mypy strict |
| `./run.sh scan-images` | every image in `docker-compose.yml` scanned with Trivy (pinned, run in Docker): exit 1 on a HIGH or CRITICAL finding that has a fix, unless `deploy/scan/trivyignore.yaml` accepts it with a reason and an expiry (needs the network; output in results/scan-images.txt, ignored by git) |
| `./run.sh deps-audit` | every locked package checked for known vulnerabilities with pip-audit (needs the network) |
| `./run.sh sbom [FILE]` | the software bill of materials of the runtime packages from `uv.lock`, as CycloneDX 1.5 JSON (written to results/sbom.cdx.json by default, ignored by git) |
| `./run.sh unit` | unit tests with in-memory fakes, with a coverage minimum |
| `./run.sh integration` | start the throwaway test container, run the integration tests, remove it |
| `./run.sh test` | check, unit and integration in one go |
| `./run.sh verify` | everything from a clean slate with a PASS/FAIL table (resets the demo data) |
| `./run.sh tls-certs [FOLDER]` | make a local CA and a localhost certificate and key for the optional TLS profile (default `.state/tls`, ignored by git) |
| `./run.sh backup [FILE]` | stop Neo4j, save the demo volume to a `.tar.gz`, start Neo4j again |
| `./run.sh restore FILE --yes` | replace the demo volume with a backup |
| `./run.sh models [install]` | install the model libraries and download the pinned embedding, re-ranking and name models (optional) |
| `./run.sh models status` | which local models are installed and downloaded |
| `./run.sh auth init` | create `.env` from `.env.example` if needed and fill every empty Keycloak secret at random (none is printed) |
| `./run.sh auth up` / `./run.sh auth down` | start Keycloak for `KG_AUTH_PROFILE` and wait until the realm answers / stop it and keep its data |
| `./run.sh auth reset` | stop Keycloak and delete its data volumes |
| `./run.sh auth status` / `./run.sh auth logs` | container health and the issuer / follow the Keycloak log |
| `./run.sh models test` | run the tests that load the real models, plus the golden questions and the red-team set on them |
| `./run.sh ollama-test` | opt-in (`KG_OLLAMA_IT=1`): the Ollama writer and the `KG_PAGE_VLM` reader against a real local Ollama with the pinned `llama3.2:3b` and `qwen2.5vl:3b`; skipped when Ollama or a model is missing. Nothing is pulled |

## Examples

```bash
./run.sh docs ingest
./run.sh docs graph build
./run.sh docs index
./run.sh docs ask "Which vendor carries the highest risk?"
./run.sh docs ask "Which vendor carries the highest risk?" --json
./run.sh docs search "notice period" --mode hybrid --limit 3
./run.sh docs metrics
./run.sh release build v2 --switch
```
