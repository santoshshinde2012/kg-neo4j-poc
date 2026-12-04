# Troubleshooting

What to check when something does not work, grouped by where it fails. Each message below is quoted from the code, and
a test checks the copy of the first table in the [project reference](reference.md#troubleshooting). The command `./run.sh health` is the fastest first check: the lines
marked FAIL name the fix.

## Start-up and Docker

| Symptom | Cause and fix |
|---|---|
| `docker not found` | Install Docker Desktop (or Docker Engine with the compose plugin) |
| `the Docker daemon is not running` | Start Docker Desktop and retry |
| `uv not found` | Install uv from https://docs.astral.sh/uv/ and retry |
| `uv.lock does not match pyproject.toml` | Run `uv lock` and commit the result |
| `port 17687 is already in use` | Another process holds the port. Run `NEO4J_BOLT_PORT=27687 ./run.sh up` and export the same variable for later commands |
| `neo4j did not become healthy` | Run `./run.sh logs`. On a low-memory machine, lower the heap in `docker-compose.yml` |
| `neo4j is not running. Run ./run.sh up first.` | Start the container, or use `./run.sh offline-demo` |
| `compose project 'kg-neo4j-poc' already belongs to` another folder | Another clone owns the containers and the volume. Set `COMPOSE_PROJECT_NAME=<unique name>` and different ports in `.env`, or run `./run.sh down` in the other clone |
| `there is no demo volume yet` | Run `./run.sh up` first |

## Settings

| Symptom | Cause and fix |
|---|---|
| `invalid settings:` | The message lists each problem on its own line. Fix the variables it names; [the configuration reference](configuration.md) lists the accepted values |
| `KG_PASSAGE_STORE=neo4j-fulltext needs KG_BACKEND=neo4j` | The passage store and the backend must agree. Pick `neo4j-fulltext` with `neo4j`, or a `memory-*` store with `memory` |
| `lives for one process` | A `memory-*` passage store with the Neo4j backend would lose its passages after the command. Use `neo4j-fulltext`, `file-keyword` or `file-vector` |
| `KG_OLLAMA_URL is` followed by your value | Use an http or https address with a host name, such as `http://localhost:11434` |
| Ports or password changed in `.env` but commands use the old ones | `run.sh` reads `.env`. Check that it has plain `KEY=value` lines and that no variable is exported in your shell |
| `who is asking?` | `docs ask`, `docs search` and the evaluations need a requester. Give `--user NAME` and one `--group NAME` per group, or set `KG_USER` and `KG_GROUPS`; see [protection](protection.md) |
| `KG_MODELS=local but the local models are not ready` | Run `./run.sh models` to install and download them, or set `KG_MODELS=offline` (or `auto`) to use the fallbacks |
| `stopped before it started` with `over the spend cap` | The estimated cost of `docs ingest` or `docs reingest` is over `KG_SPEND_CAP` (exit status 3). Raise the cap or read fewer files |

## Connection

| Symptom | Cause and fix |
|---|---|
| `cannot reach Neo4j at` | The CLI could not connect. Check `./run.sh status` and `NEO4J_URI` |
| `(AuthError)` after that message | The password in your shell or `.env` does not match the one the container was created with. `./run.sh reset` recreates it |
| `evidence_unavailable` on every question | No release is active yet. Run `./run.sh seed` |
| `Neo4j Graph Data Science is not installed` | Leiden needs Graph Data Science. `docker-compose.yml` turns it on; recreate the container with `./run.sh up`, or set `KG_COMMUNITIES=louvain` |
| `the chunks were embedded with another model` | The embedding model changed since `docs index` ran. Run `./run.sh docs index` to embed the chunks again |
| `the chunks were embedded with hashing-256, not ...; questions use hashing-256 until ./run.sh docs index embeds them again` | A warning, not an error: the index was built with the offline embedder and the local models are now installed. Questions are embedded with the index's model, so search keeps working. Run `./run.sh docs index` to embed the chunks with the local model |
| HTTP 503 `the service is not ready:` from `/v1/ask` or `/v1/search` | A setup problem, such as an index built with a model that is not available now. The detail names the fix (usually `./run.sh docs index`). A reader who may see no document gets "could not answer", never an error |

## Documents that are held back

A held file is not an error in the run. It goes to the review queue with a reason, and the rest of the corpus continues.
`./run.sh docs ingest` prints the held files and their reasons.

| Reason shown | What it means and what to do |
|---|---|
| `is password protected` | The reader cannot open an encrypted Office file, PDF or archive. Remove the password and ingest again |
| `contains macros` | An Office file has a `vbaProject.bin`. Save a copy without macros |
| `PDF contains active content` | The PDF has JavaScript, a launch action or an embedded file. Export a clean copy |
| `is an executable program, not a document` | The content is a program whatever the file name says |
| `matches the EICAR antivirus test signature` | The antivirus test file was detected, as designed |
| `clamscan exit 2` | ClamAV could not scan, usually because it has no signature database. Run `freshclam`, or set `KG_MALWARE_SCANNER=auto` to fall back to the signature check |
| `could not be converted to` | A legacy `.doc`, `.xls` or `.ppt` needs LibreOffice (or `textutil` for `.doc`). Install one, or save the file in the modern format |
| `tesseract is not installed` | `KG_OCR=tesseract` needs the program. Install it, or use `auto` or `apple-vision` |
| `macOS Vision needs a Mac with the Swift compiler` | `KG_OCR=apple-vision` works only on a Mac with the Xcode command line tools |

If a scanned page produces no text, check which OCR engine ran: `KG_OCR=none` reads nothing, and the picture block says
so in its warning.

## Questions and answers

| Symptom | Cause and fix |
|---|---|
| The answer is COULD NOT ANSWER | The evidence does not support an answer. Run `./run.sh docs gaps` to see the gap log, and check the question names a document or entity that exists |
| One person gets an answer and another gets COULD NOT ANSWER | The documents that hold it are not readable for the second requester. `./run.sh docs show --doc ID` prints a document's access rules, and `./run.sh docs audit --action access_denied` lists what was withheld, by id |
| The answer is PARTIAL ANSWER | Some parts of the question have no evidence. The answer lists which parts are missing |
| ANSWER WITH A WARNING | The evidence is weak, old, from an unread picture or in conflict. The warning says which |
| Two documents give different numbers | The system shows both with their versions. Set `valid_to` on the older document in `manifest.json` and re-ingest |
| `unsupported_question` in the first slice | The router knows two question forms there. Ask in one of those forms, or use `./run.sh docs ask` for the document layer |
| `no document` | `./run.sh docs delete` and `docs reingest --prune` need an id that exists. List ids with `./run.sh docs show` |
| `no answer` followed by an id in the audit trail | Feedback needs the id of an answer that was given in this audit trail |

## Sign-in

| Symptom | Cause and fix |
|---|---|
| `is not an OpenID Connect issuer (is Keycloak up? ./run.sh auth up)` | Keycloak is not running or not ready. Run `./run.sh auth up` (it waits for the health check) and `./run.sh auth status` |
| `./run.sh auth up` says a secret is empty | Run `./run.sh auth init` once; it fills every empty Keycloak secret in `.env` at random |
| `not signed in; sign in with ./run.sh auth login` | No sign-in is stored, or the session ended (sign-out, or the refresh token expired). Run `./run.sh auth login` |
| The device login waits and then fails with `expired_token` | The code was not approved within ten minutes. Run the login again and approve it in the browser |
| `no secure credential store is available (...)`, or `the credential store could not be read` | The token store needs a real credential store. On a server, use the HTTP API with tokens from the caller instead of `auth login` |
| `note: asking as 'NAME' as stated (not verified ...)` | `--user` or `KG_USER` was given, so the question is asked as a typed name. Leave them out to ask as the signed-in user, or set `KG_AUTH=oidc` to refuse typed names |
| The API answers 401 `sign-in needed: no token` | The request has no `Authorization: Bearer` header |
| The API answers 401 with another reason | The token failed a check; the reason names it (`expired`, `wrong audience`, `bad signature` and so on). The table in [sign-in.md](sign-in.md#how-a-token-is-checked) lists them |
| The API answers 403 `disabled` | The account is disabled or deleted in Keycloak (`KG_MEMBERSHIP=live`) |
| The API answers 503 | The signing keys or the live group read could not be fetched, so the API refuses rather than guess. Check `./run.sh auth status` and the sync client secret |
| A removed user still sees a document | With `KG_MEMBERSHIP=token`, groups come from the access token, so a change applies when it expires (five minutes). Use `KG_MEMBERSHIP=live` for the next request |
| A rights change at the source is not seen | Run `./run.sh docs acl-refresh FOLDER --check` to list the drift, then `./run.sh docs acl-refresh FOLDER` to apply it; ingest keeps the rights of a document whose text did not change |
| A member of `/finance/ap` does not see a `group:finance` document | Groups do not inherit. List the subgroup in the source, or map both paths to the source name in a `KG_PRINCIPAL_MAP` file |

## Optional models, tracing and TLS

| Symptom | Cause and fix |
|---|---|
| `HHEM could not be loaded, the lexical judge is used instead` | `KG_JUDGE_MODEL=hhem` needs the `models` group: run `uv sync --group models`. The first claim downloads about 440 MB into the Hugging Face cache, so the first run needs the network; later runs work offline. The report names the judge that decided, so a fallback is never silent |
| `HHEM failed on a claim, the lexical judge is used instead` | The model loaded but failed on one claim (often memory). That claim is judged lexically and counted; close other heavy programs and run again |
| `fell back to OCR` in the log, or `the page reader` model `failed and no OCR engine is available` | The `KG_PAGE_VLM` model did not answer: start Ollama, pull the model (for example `ollama pull qwen2.5vl:3b`) and check `KG_OLLAMA_URL`. Without a working OCR engine as well the page goes to review. A vision model takes about 20 seconds a page on a laptop, so large scans are slow |
| `KG_OTEL=otlp needs the observability group` | Run `uv sync --group observability`. Until then tracing stays off and every command still works |
| No spans in Jaeger | Start it with `docker compose --profile observability up -d jaeger`, set `KG_OTEL=otlp`, and open http://127.0.0.1:16686. Spans are sent in batches, so wait a few seconds after the command ends. Metrics are not sent to Jaeger; read them from `GET /metrics` |
| `is not a file (make one with ./run.sh tls-certs)` | `NEO4J_CA_FILE`, `KG_API_TLS_CERT` or `KG_API_TLS_KEY` points at a missing file. Run `./run.sh tls-certs` (it writes to `.state/tls`), or fix the path |
| `NEO4J_CA_FILE needs NEO4J_URI with bolt:// or neo4j://` | The driver turns encryption on itself when a CA file is given, so it refuses the `+s` and `+ssc` schemes with it. Use `bolt://localhost:17687` with `NEO4J_CA_FILE` |
| `auth-prod serves HTTPS and needs a certificate` or `KG_OIDC_CA_FILE ... is not a file` | Run `./run.sh auth init`: it writes the local CA and certificate to `.state/keycloak-tls`. A certificate check failure some weeks later means the 90 days are over: delete `.state/keycloak-tls`, run `./run.sh auth init`, then `./run.sh auth down` and `./run.sh auth up` |
| `./run.sh ask and ./run.sh api sign in as NEO4J_APP_USER, which ./run.sh up creates` | Neo4j was started before the answering account existed, or the demo volume was replaced. Run `./run.sh up` (it creates or replaces the account and keeps the data) |
| `KG_API_TLS_CERT and KG_API_TLS_KEY go together` | Set both to serve the API over HTTPS, or neither for plain HTTP on 127.0.0.1 |
| Neo4j stops answering, or the driver reports a certificate check failure, some weeks after TLS worked | The local certificates last 90 days. Run `./run.sh tls-certs` again and restart Neo4j with the TLS overlay. A certificate made for another host name also fails the check: the local one covers `localhost` and 127.0.0.1 only |

## When the machine sleeps or goes offline

| Symptom | Cause and fix |
|---|---|
| Token tests such as "not yet valid" or "issued in the future" fail once, right after the laptop wakes | The clock jumped while the tests ran. Run `./run.sh unit` again; they pass when the clock is steady |
| `./run.sh integration` was cut off (sleep, lost connection) and the next run cannot start its containers | The throwaway test containers were left behind. Remove them (this never touches the demo volume or the `auth-dev` and `auth-prod` data) with the commands below, then run the tests again |
| A model download stopped halfway | Run the same command again when the network is back: `./run.sh models` and the Hugging Face cache resume or start the file again. Offline, the fallbacks are used and the reports say so |

```bash
docker compose -p kg-neo4j-poc-authtest --profile auth-test down -v
docker compose --profile test rm -sfv neo4j-test
KEYCLOAK_ADMIN_PASSWORD=x KG_SYNC_CLIENT_SECRET=x KEYCLOAK_DB_PASSWORD=x docker compose -p kg-neo4j-poc-authprodtest --profile auth-prod down -v
```

With another `COMPOSE_PROJECT_NAME`, use that name in place of `kg-neo4j-poc`. The placeholder values only satisfy the
compose file; the command removes the throwaway pair and its volumes.

## Tests and checks

| Symptom | Cause and fix |
|---|---|
| `./run.sh verify` ends with FAIL | Open the log named in the detail column, `results/verify/<n>-<stage>.log`. A stage after a failed `reset+up` shows SKIP |
| Integration tests fail to connect | `./run.sh integration` starts `neo4j-test`, a throwaway `keycloak-test` and a throwaway `auth-prod` pair itself. Check that ports 17688, 18081 and 18082 are free (or move them with `NEO4J_TEST_BOLT_PORT`, `KEYCLOAK_TEST_PORT` and `KEYCLOAK_PROD_TEST_PORT`). Production-mode Keycloak builds on first start and can take two minutes |
| A real-tool test is skipped | Tesseract, ClamAV or LibreOffice is not installed. That is expected, and the other tests do not need them |
| A test marked `models` is skipped | The local models are not downloaded. Run `./run.sh models`, then `./run.sh models test` |
| The docs tests fail after a command's output changed | Run the capture script named in [the contributing guide](../CONTRIBUTING.md) and commit the refreshed pages |

## Two clones, one demo volume

`./run.sh reset` in one clone removed the data of another. Both clones used the default project name `kg-neo4j-poc`, so
they share the volume `kg-neo4j-poc_neo4j-data`. Set a unique `COMPOSE_PROJECT_NAME` (and different ports) in each
clone's `.env` before its first `./run.sh up`; see the [project reference](reference.md#configuration).

## Still stuck

Run `./run.sh health` and `./run.sh logs`, then open an issue with the output. [SECURITY.md](../SECURITY.md) explains
how to report a security problem privately.
