# Project reference

Quick start, commands, configuration, the test suite, design, project layout, troubleshooting, production readiness, limits and clean-up. For the workflow itself, start at the [README](../README.md).

## Quick start

### Prerequisites

| Tool | Version tested | Notes |
| --- | --- | --- |
| Docker Desktop (or Docker Engine with Compose) | 4.93.0 (Engine 29.8.1, Compose v5.5.1) on macOS Apple silicon | About 1 GB of free memory for the Neo4j container |
| [uv](https://docs.astral.sh/uv/) | 0.12 or later | Installs Python and the dependencies |
| Python | 3.12 | `uv` fetches it if missing (`requires-python >= 3.12`) |
| bash | macOS or Linux default | Runs `run.sh` |

Free ports on the host, bound to 127.0.0.1: **17474** (Neo4j HTTP / Browser) and **17687** (Bolt). Sign-in adds
**18080** (Keycloak). The integration tests use **17475** and **17688** (a throwaway Neo4j) and **18081** and **18082**
(throwaway Keycloak servers). Image pulled on first run: `neo4j:2026.10.2-community-trixie`, pinned in
`docker-compose.yml`. No API keys, accounts or network access are needed after the image pull.
Optional extras, all off by default:

| Extra | Turn it on | Read more |
| --- | --- | --- |
| Local embedding, re-ranking and name models | `./run.sh models` | [local models](infrastructure.md#local-models) |
| HHEM faithfulness judge | `uv sync --group models`, then `KG_JUDGE_MODEL=hhem` | [answers](answers.md) |
| Tracing to Jaeger | `uv sync --group observability`, `docker compose --profile observability up -d jaeger`, then `KG_OTEL=otlp` | [traces and metrics](operations.md#traces-and-metrics) |
| TLS for Bolt and the API | `./run.sh tls-certs`, then the `deploy/tls/compose.tls.yml` overlay | [TLS](operations.md#tls-for-bolt-and-the-api-optional) |
| Sign-in with Keycloak | `./run.sh auth init`, `./run.sh auth up` | [sign-in](sign-in.md) |
| A vision model for scanned pages | an Ollama vision model in `KG_PAGE_VLM` | [document types](document-types.md) |

To use other ports, copy `.env.example` to `.env` and change them; a second clone beside this one also needs its own
`COMPOSE_PROJECT_NAME`. Rough timings from a fresh clone on an Apple-silicon laptop with the images already pulled:
`check` 10 s, `unit` 75 s, `up` 20 to 30 s, `demo` 15 s, the one-PDF ingest, index and graph build 15 s together,
`auth up` 30 s, and `verify` about 8 minutes (most of it the integration tests). The first run also downloads the
dependencies and the images. A fresh clone without the `observability` group skips one unit test (the OTLP exporter).

> [!WARNING]
> The default password `kgpoc-local-only` is for this local container only. The settings check refuses it for any
> Neo4j address that is not local.

### Check the code (no Docker)

```bash
git clone https://github.com/santoshshinde2012/kg-neo4j-poc.git && cd kg-neo4j-poc
uv sync                 # create .venv and install dependencies, once
./run.sh check          # ruff, ruff format, mypy strict
./run.sh deps-audit     # known vulnerabilities in the locked packages (pip-audit, needs the network)
./run.sh scan-images    # known vulnerabilities in every Compose image (Trivy in Docker, needs the network)
./run.sh unit           # unit tests with a coverage report, under a minute
./run.sh offline-demo   # the full walkthrough on in-memory adapters
```

### Try it in one command (Docker running)

```bash
./run.sh up      # pulls neo4j:2026.10.2-community-trixie, waits for the health check, creates constraints
./run.sh demo    # reset, seed v1, seven questions, a bad release, a good release, rollback
```

> [!TIP]
> Neo4j Browser is at <http://localhost:17474> (user `neo4j`, password `kgpoc-local-only`). Paste a query from
> [Graph model](overview.md#graph-model) to see the release-scoped graph.

### Try the document flow (Docker running)

The same Neo4j also holds the document-intelligence layer. These five commands read the two sample files (a contract and
a vendor risk review with a table, a chart and a scanned page), build the graph, index the chunks and ask a question:

```bash
./run.sh up
./run.sh docs ingest examples/flow/input
./run.sh docs graph build
./run.sh docs index
./run.sh docs ask "Which vendor carries the highest risk?"
```

The answer starts with a rung label and lists its sources. [The documents walkthrough](document-walkthrough.md)
runs this flow step by step, with a diagram, the input and the real output for each step, and shows the other three
rungs.

### Run the walkthrough by hand (Docker running)

Release ids continue from the last release stored in the demo volume. Run `./run.sh reset` first if you want the
R0001, R0002, R0003 numbering shown in the walkthrough.

```bash
./run.sh up
./run.sh seed v1
./run.sh ask "Which appliances can cook Chicken wings in Convection mode?"
./run.sh ask "Which appliances can cook Chicken wings in Convection mode, and at what temperature?"
./run.sh ask "Which appliances can cook Chicken wings in Convection mode, and at what temperature?" \
    --region EU --accessory "Wire rack"
./run.sh release build v2 --fault stale-temperature:HO-600:200
./run.sh release build v2 --switch
./run.sh release rollback
./run.sh release list
```

### Run everything in one go

```bash
./run.sh verify   # clean slate: check, unit, reset+up, seed, demo, offline-demo, integration, then a PASS/FAIL table
```

> [!TIP]
> `./run.sh verify` is the one command to trust: it proves the whole POC from a clean slate.

`verify` resets the demo data, runs every stage (including `health`), keeps one log per stage in `results/verify/`, and exits non-zero if
any stage fails. It leaves Neo4j running with the demo data loaded. `./run.sh test` is the shorter loop (check, unit and
integration without touching the demo data).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/verify-pipeline-dark.svg">
    <img src="images/verify-pipeline-light.svg" alt="run.sh verify runs eight stages from a clean slate: check, unit, reset and up, seed, demo, health, offline demo and integration." width="900">
  </picture>
</p>

Result of a clean-slate run on macOS (Apple silicon, Docker Desktop, a busy machine), 2026-12-04 (IST); the full table
is saved in `results/verify-summary.txt`:

```text
stage            result    time  detail
check            PASS       13s  mypy strict: 429 source files
unit             PASS      103s  1646 passed, 4 deselected, coverage 95%
reset+up         PASS       39s  
seed             PASS       12s  
demo             PASS       11s  
health           PASS        6s  ready
offline-demo     PASS        4s  
integration      PASS      202s  59 passed, 5 skipped, coverage 97%
total            PASS      390s  Neo4j is still up with the demo data loaded
```

The 5 skipped tests are the opt-in real Ollama tests (`./run.sh ollama-test`).

### Where to read next

| I want to | Read |
|---|---|
| see the document flow with real output, including a warning, a partial answer and a decline | [docs/document-walkthrough.md](document-walkthrough.md) |
| follow one sample through all seven stages, box by box | [docs/flow/README.md](flow/README.md) |
| follow ONE PDF in thirteen stages, from the file to a cited answer and its removal, with a diagram, real output and Neo4j Browser views for each stage | [docs/one-pdf-journey.md](one-pdf-journey.md) |
| follow the appliance example with a bad release and a rollback | [docs/walkthrough.md](walkthrough.md) |
| find any page of the docs | [docs/README.md](README.md) |
| look up a command and its options | [docs/cli.md](cli.md) |
| look up a setting, its default and its accepted values | [docs/configuration.md](configuration.md) |
| fix an error message or a held file | [docs/troubleshooting.md](troubleshooting.md) |
| see what is production-grade, what a deployment would swap and the checklist | [docs/production-readiness.md](production-readiness.md) |
| look up a term used in the docs and the code | [docs/glossary.md](glossary.md) |
| see which package implements which stage | [docs/architecture.md](architecture.md) |
| run it, back it up, monitor it | [docs/operations.md](operations.md) and [docs/running.md](running.md) |
| take it to real documents: phases, gates, the 17 open decisions | [docs/rollout.md](rollout.md) |
| size the hosting and the cost | [docs/infrastructure.md](infrastructure.md) |
| understand scanning, personal data and the red-team test | [docs/protection.md](protection.md) |
| see every box of the seven stages with its code, command and test | [docs/stage-checklist.md](stage-checklist.md) |
| see what changed in each release | [CHANGELOG.md](../CHANGELOG.md) |

## Commands

Every command with its options and an example is in the [CLI reference](cli.md). The tables below are the short
version.

| Command | What it does |
|---|---|
| `./run.sh up` | start Neo4j, wait for health, create constraints and indexes |
| `./run.sh seed [v1\|v2\|<folder>]` | build, validate and activate a dataset (a name under `data/datasets/` or any folder, such as `examples/walkthrough/toaster-v1`) |
| `./run.sh demo` | the full walkthrough below |
| `./run.sh ask "<question>" [--region EU] [--accessory "Wire rack"] [--cook-time ...] [--release R0001] [--json] [--trace]` | one question; `--trace` also prints every Neo4j query it ran (needs Neo4j) |
| `./run.sh release build <dataset\|folder> [--fault ...] [--switch]` | build and validate a candidate beside the live release |
| `./run.sh release list \| active \| history \| switch <id> \| rollback \| discard <id>` | manage releases |
| `./run.sh ingest-report [v1\|v2\|<folder>]` | dry run: what would be published, held or reported unsupported |
| `./run.sh offline-demo` | the demo on in-memory adapters |
| `./run.sh migrate-demo` | rebuild the document graph, then move it from ontology `docint/1` to `docint/2` (`LOCATED_IN`) step by step; see [docs/ontology-migration.md](ontology-migration.md) |
| `./run.sh check` / `unit` / `integration` / `test` | quality gates (output in `results/`) |
| `./run.sh verify` | everything from a clean slate with a PASS/FAIL table and timings; resets the demo data |
| `./run.sh health [--json]` | readiness: server, database, schema, active release; exit 1 when not ready |
| `./run.sh docs ingest [<folder>]`, `docs show [--as-of DATE] [--doc ID]`, `docs check` | the document corpus (contracts, vendors, policies): sections, chunks with a where-am-I line, tables, versions with valid dates, and its integrity rules. `docs ingest data/docint/types` reads one file of every type (PDF with text, a table, a chart picture and a scanned page, Word, PowerPoint, Excel, HTML, CSV and more); see [docs/document-types.md](document-types.md) for what each type gives and where it stops, and [docs/stage-checklist.md](stage-checklist.md) for the box-by-box checklist |
| `./run.sh docs graph build`, `graph show [--name NAME]`, `graph review`, `graph decide PAIR same\|different`, `graph undo SAMEAS`, `graph eval`, `graph check`, `graph prune`, `graph communities [--refresh] [--full]` | the entity graph over the stored corpus: a checked extraction, mentions, layered entity resolution with a review queue and undo, `REFERS_TO` links between sections, evidence on every fact, and community reports for whole-collection questions; see [docs/entity-graph.md](entity-graph.md) and [docs/communities.md](communities.md) |
| `./run.sh docs index`, `docs search QUERY [--mode keyword\|vector\|hybrid\|rerank] [--as-of DATE]`, `docs search-eval`, `docs vector-recall` | embed the chunks into the vector index, search them by keyword, vector, rank fusion or re-rank, measure what the where-am-I line adds, and measure the recall of the quantized vector index against exact search; see [docs/search.md](search.md) |
| `./run.sh docs ask QUESTION [--as-of DATE] [--json] [--user NAME] [--group NAME]`, `docs ask-eval`, `docs answer-baseline` | route a question to one of five paths, gather evidence, write cited claims, check them and say how far the system may commit (answer, warning, partial, decline); `ask-eval` scores faithfulness and citation precision, and `answer-baseline` asks the golden questions with the graph off and on; see [docs/answers.md](answers.md) |
| `./run.sh docs ocr-quality [--strict]`, `docs acl-refresh [FOLDER] [--dry-run\|--check]` | score the OCR confidence of every page read from a picture and mark the weak ones for review ([document types](document-types.md)); copy changed access rules from the source manifest to the stored documents, or with `--check` exit 1 when they differ ([protection](protection.md)) |
| `./run.sh docs redact TEXT` | show what personal-data masking does to a text; ingest masks personal data before any index, captures the source's access rules, which every question then enforces, and scans files for malware; see [docs/protection.md](protection.md) |
| `./run.sh docs reingest [<folder>] [--dry-run] [--prune]` | compare the folder with what is stored (by file hash, archives by their members), re-read only what changed, then rebuild the entity graph, communities and search index and write an audit event; `--prune` also removes documents whose file is gone; see [docs/running.md](running.md) |
| `./run.sh docs audit`, `gaps`, `gap-close`, `report`, `feedback`, `metrics`, `quality`, `canary`, `compare`, `delete` | the audit trail, the gap log with a weekly review, one-tap reports, metrics, answer quality, canary questions, compare with the last good run, and a delete that removes what only that file supported; see [docs/running.md](running.md) |
| `./run.sh auth init\|up\|down\|reset\|status\|logs\|login\|whoami\|logout` | optional sign-in with Keycloak in Docker Compose (`auth-dev` or `auth-prod` profile); see [sign-in](sign-in.md) |
| `./run.sh api [--host H] [--port P]` | the HTTP API on 127.0.0.1:18000: `POST /v1/ask`, `POST /v1/search` and `GET /v1/whoami` with a bearer token, `GET /healthz`, and `GET /metrics` for a metrics scraper (no token, no user or question in the labels); see [sign-in](sign-in.md) and [operations](operations.md#metrics-endpoint) |
| `./run.sh ollama-test` | opt-in: the Ollama writer and the `KG_PAGE_VLM` page reader against a real local Ollama with `llama3.2:3b` and `qwen2.5vl:3b` (pull them yourself); skipped with the reason when Ollama or a model is missing ([answers](answers.md#real-ollama-tests)) |
| `./run.sh scan-images` | scan every Compose image with Trivy in Docker; fail on HIGH or CRITICAL findings that have a fix, except those accepted in `deploy/scan/trivyignore.yaml` |
| `./run.sh deps-audit` | check every locked package for known vulnerabilities with pip-audit (needs the network) |
| `./run.sh sbom [FILE]` | write a CycloneDX 1.5 software bill of materials of the runtime packages pinned in `uv.lock` |
| `./run.sh models [install\|status\|test]` | optional local models: install the libraries and download the pinned embedding, re-ranking and name models, show what is in place, or run the tests that load them |
| `./run.sh status` / `logs` / `down` / `reset` | operations |
| `./run.sh tls-certs [folder]` | make a local CA and a localhost certificate and key for the optional TLS profile ([operations guide](operations.md#tls-for-bolt-and-the-api-optional)) |
| `./run.sh backup [file]` | stop Neo4j, save the demo volume to a `.tar.gz` (default `backups/`), start Neo4j again ([operations guide](operations.md#backup-and-restore)) |
| `./run.sh restore <file> --yes` | replace the demo volume with a backup; refuses to run without `--yes` |
| `./run.sh help` | every command with a one-line description, the exit status convention and where settings come from |

Supported question forms:

- `Which appliances can cook <food> in <mode> mode[, and at what temperature]?`
- `What does the <appliance> manual say about <topic>?`

Anything else returns `unsupported_question`. The complete output of a real run is in
[`results/sample-demo-output.txt`](../results/sample-demo-output.txt). Excerpts follow; the `Unchecked:` line that ends
every answer is shown once.

### Walkthrough with real output

<p align="center">
  <img src="images/ask-output.svg" alt="Terminal: release list, then a temperature question with region and accessory answered with two cited findings" width="900">
</p>

<details>
<summary>Seed v1: what was read, held and reported, then the gates</summary>

```text
documents read: 3 ['MAN-600@2', 'MAN-450@1', 'MAN-300@1']
  reader markdown-text   MAN-300@1
  reader pdf-text-layer  MAN-450@1
  reader markdown-text   MAN-600@2
unsupported (reported, not extracted): 1
  - MAN-700@1 (manuals/steam-oven-700-manual-scan.png): no reader registered for '.png'
held for review (not published to the graph): 3
  - MAN-300@1 p.1 (Cooking guide, row 2) [Chicken wings / Convection / 400 °F]: unit '°F' is not in the contract ['°C']
  - MAN-300@1 p.1 (Cooking guide, row 3) [Toast / Grill / 200 °C]: footnote F2 is cited but its text was not found in the table's pages
  - MAN-300@1 p.1 (Cooking guide, row 4) [Toast / Dehydrate / 60 °C]: mode 'Dehydrate' is not in the governed vocabulary
warnings: 1
  - MAN-300@1: manual names 'AirFryer 300', catalog names 'Air Fryer 300'; catalog identity used, manual text kept as evidence
release R0001  dataset=v1  schema=manual-slice/1
  graph artifact   neo4j-graph:R0001
  passage artifact neo4j-fulltext:R0001
  documents        MAN-300@1 sha256:346056231b54, MAN-450@1 sha256:923461431692, MAN-600@2 sha256:bab3482e027a
  counts           {'instructions': 7, 'passages': 22, 'held_for_review': 3, 'unsupported': 1}
  validation:
    [PASS] document-coverage     3 read, 1 unsupported and reported
    [PASS] review-queue          3 instruction(s) held, 1 file(s) unsupported, 1 warning(s)
    [PASS] graph-integrity       7 instructions, 14 entities, 3 documents, contract relationships only
    [PASS] evidence-alignment    7/7 assertions supported
    [PASS] retrieval-visibility  3/3 documents queryable
    [PASS] golden-questions      7/7 passed
  activated: readers now use R0001 (previous: none)
```

</details>

<details>
<summary>The graph answers "which"</summary>

```text
Q: Which appliances can cook Chicken wings in Convection mode?
Status: answered (release R0001)
Supported findings:
  - Compact Oven 450 (region EU, Baking tray)  <MAN-450@1 p.1 (1. Cooking guide, row 2)>
  - Compact Oven 450 (region EU, Wire rack)  <MAN-450@1 p.1 (1. Cooking guide, row 1)>
  - Home Oven 600 (region EU, Wire rack)  <MAN-600@2 p.2 (Cooking guide, row 1)>
Note: Manuals are region specific; this covers indexed regions ['EU'].
Unchecked: Separate documents a manual can refer readers to (for example accessory sheets or regional safety notices) are not indexed in this slice and were not checked.
```

</details>

<details>
<summary>A temperature question without context asks for the missing setup</summary>

```text
Q: Which appliances can cook Chicken wings in Convection mode, and at what temperature?
Status: needs_context (release R0001)
Conditional manual entries (no temperature is stated until the missing context is given):
  - Compact Oven 450: 200 °C, Baking tray, cook time '25 to 30 minutes', region EU [F1: Preheat the oven for 5 minutes first.]  <MAN-450@1 p.1 (1. Cooking guide, row 2)>
  - Compact Oven 450: 210 °C, Wire rack, cook time '20 to 25 minutes', region EU  <MAN-450@1 p.1 (1. Cooking guide, row 1)>
  - Home Oven 600: 200 °C, Wire rack, cook time '25 to 30 minutes', region EU [F1: Preheat the oven for 10 minutes first.]  <MAN-600@2 p.2 (Cooking guide, row 1)>
Missing context:
  - region: manuals are written per region (power supply, accessories, safety rules), so a temperature needs the region
  - accessory: Compact Oven 450 has separate entries for Baking tray and Wire rack
Note: Showing conditional manual entries only. No temperature is stated for a specific setup.
```

</details>

<details>
<summary>The same question with region and accessory states the temperature</summary>

```text
$ ./run.sh ask "Which appliances can cook Chicken wings in Convection mode, and at what temperature?" \
    --region EU --accessory "Wire rack"
Q: Which appliances can cook Chicken wings in Convection mode, and at what temperature?
Status: answered (release R0001)
Supported findings:
  - Compact Oven 450: 210 °C, Wire rack, cook time '20 to 25 minutes', region EU  <MAN-450@1 p.1 (1. Cooking guide, row 1)>
  - Home Oven 600: 200 °C, Wire rack, cook time '25 to 30 minutes', region EU [F1: Preheat the oven for 10 minutes first.]  <MAN-600@2 p.2 (Cooking guide, row 1)>
```

</details>

<details>
<summary>What the manual says, a cross-page PDF row, an empty graph, and an ambiguous name</summary>

```text
Q: What does the Home Oven 600 manual say about cleaning?
Status: answered (release R0001)
Passages:
  - <MAN-600@2 p.1 (Cleaning)> Cleaning. Let the oven cool before cleaning. Wipe the inside with a damp cloth. Do not use abrasive pads on the glass door.
Note: Passages are quoted from MAN-600@2 only (scoped by the graph).

Q: Which appliances can cook Toast in Grill mode, and at what temperature?
Status: answered (release R0001)
Supported findings:
  - Compact Oven 450: 230 °C, Wire rack, cook time '3 to 4 minutes', region EU [F1: Preheat the oven for 5 minutes first.]  <MAN-450@1 p.2 (1. Cooking guide, row 3)>

Q: Which appliances can cook Whole chicken in Rotisserie mode?
Status: no_extracted_assertion (release R0001)
Passages:
  - <MAN-300@1 p.1 (Recipes in testing)> Recipes in testing. Whole chicken in Rotisserie mode is still being tested. This manual gives no setting for Rotisserie yet.
Note: No matching extracted assertion was found in this release. That is not evidence that the manual has no such instruction.

Q: Which appliances can cook Chicken in Convection mode?
Status: ambiguous_name (release R0001)
Candidates:
  - 'Chicken': FOOD-CHICKEN-WINGS (Chicken wings), FOOD-WHOLE-CHICKEN (Whole chicken)
Note: 'Chicken' matches 2 Food entities; choose one instead of letting us guess.
```

</details>

<details>
<summary>A bad release is rejected; a good v2 activates; rollback restores R0001</summary>

```text
==> 4/7 a bad candidate: v2 with a stale graph fact (HO-600 keeps 200 °C, its revised manual says 190 °C)
release R0002  dataset=v2 (faults: stale-temperature:HO-600:200)  schema=manual-slice/1
  graph artifact   neo4j-graph:R0002
  passage artifact neo4j-fulltext:R0002
  documents        MAN-300@1 sha256:346056231b54, MAN-450@1 sha256:923461431692, MAN-600@3 sha256:b5f3ce933c2e
  counts           {'instructions': 7, 'passages': 22, 'held_for_review': 3, 'unsupported': 1}
  validation:
    [PASS] document-coverage     3 read, 1 unsupported and reported
    [PASS] review-queue          3 instruction(s) held, 1 file(s) unsupported, 1 warning(s)
    [PASS] graph-integrity       7 instructions, 14 entities, 3 documents, contract relationships only
    [FAIL] evidence-alignment    6/7 assertions supported; first failures: MAN-600@3 p.2 (Cooking guide, row 1): passage does not state the temperature '200'
    [PASS] retrieval-visibility  3/3 documents queryable
    [FAIL] golden-questions      5/7 passed; 'Which appliances can cook Chicken wings in Convection mode?': expected ['CO-450', 'HO-600'], got ['CO-450'] | 'Which appliances can cook Chicken wings in Convection mode, and at what temperature?': expected ['CO-450', 'HO-600'], got ['CO-450']
  NOT activated: R0002 failed validation; readers still use the current release
active release is still R0001

-- inspecting the failed candidate directly (never served by default):
Q: Which appliances can cook Chicken wings in Convection mode, and at what temperature?
Status: answered (release R0002)
Supported findings:
  - Compact Oven 450: 210 °C, Wire rack, cook time '20 to 25 minutes', region EU  <MAN-450@1 p.1 (1. Cooking guide, row 1)>
Withheld (graph assertion not supported by its passage):
  - Home Oven 600 MAN-600@3 p.2 (Cooking guide, row 1): passage does not state the temperature '200'
Note: Pinned to non-active release R0002 (failed) for inspection.
Unchecked: Separate documents a manual can refer readers to (for example accessory sheets or regional safety notices) are not indexed in this slice and were not checked.

==> 5/7 a good candidate: v2 (manual MAN-600 version 3 changes 200 °C to 190 °C), validate, switch
release R0003  dataset=v2  schema=manual-slice/1
  graph artifact   neo4j-graph:R0003
  passage artifact neo4j-fulltext:R0003
  documents        MAN-300@1 sha256:346056231b54, MAN-450@1 sha256:923461431692, MAN-600@3 sha256:b5f3ce933c2e
  counts           {'instructions': 7, 'passages': 22, 'held_for_review': 3, 'unsupported': 1}
  validation:
    [PASS] document-coverage     3 read, 1 unsupported and reported
    [PASS] review-queue          3 instruction(s) held, 1 file(s) unsupported, 1 warning(s)
    [PASS] graph-integrity       7 instructions, 14 entities, 3 documents, contract relationships only
    [PASS] evidence-alignment    7/7 assertions supported
    [PASS] retrieval-visibility  3/3 documents queryable
    [PASS] golden-questions      7/7 passed
  activated: readers now use R0003 (previous: R0001)
Q: Which appliances can cook Chicken wings in Convection mode, and at what temperature?
Status: answered (release R0003)
Supported findings:
  - Compact Oven 450: 210 °C, Wire rack, cook time '20 to 25 minutes', region EU  <MAN-450@1 p.1 (1. Cooking guide, row 1)>
  - Home Oven 600: 190 °C, Wire rack, cook time '25 to 30 minutes', region EU [F1: Preheat the oven for 10 minutes first.]  <MAN-600@3 p.2 (Cooking guide, row 1)>
Unchecked: Separate documents a manual can refer readers to (for example accessory sheets or regional safety notices) are not indexed in this slice and were not checked.

==> 6/7 roll back to the last good release
active release: R0001 (was R0003)
Q: Which appliances can cook Chicken wings in Convection mode, and at what temperature?
Status: answered (release R0001)
Supported findings:
  - Compact Oven 450: 210 °C, Wire rack, cook time '20 to 25 minutes', region EU  <MAN-450@1 p.1 (1. Cooking guide, row 1)>
  - Home Oven 600: 200 °C, Wire rack, cook time '25 to 30 minutes', region EU [F1: Preheat the oven for 10 minutes first.]  <MAN-600@2 p.2 (Cooking guide, row 1)>
Unchecked: Separate documents a manual can refer readers to (for example accessory sheets or regional safety notices) are not indexed in this slice and were not checked.

==> 7/7 release list and append-only history
release  status     created_at                 dataset
R0001    active     2026-11-28T14:47:25+00:00  v1
R0002    failed     2026-11-28T14:47:26+00:00  v2 (faults: stale-temperature:HO-600:200)
R0003    retired    2026-11-28T14:47:26+00:00  v2
```

</details>

Fault injectors for your own experiments: `--fault stale-temperature:<APPLIANCE_ID>:<TEMPERATURE>` (one graph fact no
longer matches its passage) and `--fault drop-passages:<DOC_ID>` (an index sync that skipped a document).

Hostile input is treated as data, not as a query. Both of these return `unknown_name` and change nothing:

```bash
./run.sh ask "Which appliances can cook x') MATCH (n) DETACH DELETE n // in Convection mode?"
./run.sh ask "Which appliances can cook Chicken wings AND OR * ~ in Convection mode?"
```

Errors name the fix: `./run.sh ask` against a stopped database says to run `./run.sh up`, a wrong password or port says
`cannot reach Neo4j at <uri>`, an unknown dataset, release id or `--fault` is reported as a one-line error, and
an unknown flag prints the usage text and exits with status 2. `./run.sh ask` or `./run.sh release` with nothing after
it, and `./run.sh status` while the database is stopped, print the command list first.

## Configuration

| Variable | Default | Meaning |
|---|---|---|
| `COMPOSE_PROJECT_NAME` | `kg-neo4j-poc` | names the containers, network and demo volume; set a unique value (and different ports) to run a second clone side by side |
| `NEO4J_URI` | `bolt://localhost:17687` | demo database (follows `NEO4J_BOLT_PORT` when unset) |
| `NEO4J_USER` / `NEO4J_DATABASE` | `neo4j` / `neo4j` | login and database name the CLI uses |
| `NEO4J_APP_USER` / `NEO4J_APP_PASSWORD` / `KG_NEO4J_READ_ONLY` | `kgpoc_app` / empty (random, in `.state/neo4j-app-password`) / empty | the account, password and read access mode of `ask`, `docs ask`, `docs search` and `api` (`./run.sh up` creates the account) |
| `NEO4J_PASSWORD` | `kgpoc-local-only` | local container password (read by `docker-compose.yml` for both containers). At least 8 characters; the default is refused for any Neo4j that is not on this machine |
| `NEO4J_CA_FILE` | empty | a CA certificate: Bolt is encrypted and the server certificate checked against it |
| `NEO4J_CONNECT_TIMEOUT` / `NEO4J_CONNECT_RETRIES` / `NEO4J_RETRY_SECONDS` | `10` / `3` / `15` | seconds to open a connection, start-up attempts with backoff, seconds a transaction is retried after a transient error |
| `KG_AUTH_PROFILE` | `dev` | which Keycloak setup `./run.sh auth` uses: `dev` (development mode, plain HTTP, this machine only) or `prod` (production mode on PostgreSQL, HTTPS with a local CA) |
| `KEYCLOAK_PORT` / `KEYCLOAK_TEST_PORT` / `KEYCLOAK_PROD_TEST_PORT` | `18080` / `18081` / `18082` | host ports of Keycloak, of the throwaway `keycloak-test` and of the throwaway `auth-prod` copy, bound to 127.0.0.1 |
| `KEYCLOAK_ADMIN_USER` / `KEYCLOAK_ADMIN_PASSWORD` | `kgpoc-admin` / empty | the bootstrap administrator of Keycloak; `./run.sh auth init` writes a random password to `.env` |
| `KG_SYNC_CLIENT_SECRET` | empty | the secret of the `kgpoc-sync` service account; `./run.sh auth init` writes a random value |
| `KEYCLOAK_DB_PASSWORD` | empty | PostgreSQL password of the `auth-prod` profile; `./run.sh auth init` writes a random value |
| `KEYCLOAK_LOG_LEVEL` | `info` | Keycloak server log level |
| `KG_OIDC_ISSUER` / `KG_OIDC_CLIENT` / `KG_OIDC_AUDIENCE` | the local realm / `kgpoc-cli` / `kgpoc-api` | the realm whose tokens are accepted, the login client, and the audience a token must name |
| `KG_OIDC_CA_FILE` / `KEYCLOAK_TLS_DIR` | empty (`.state/keycloak-tls/ca.crt` with `KG_AUTH_PROFILE=prod`) / `./.state/keycloak-tls` | the CA bundle the https issuer is checked against, and the folder of the local CA and certificate that `./run.sh auth init` writes for `auth-prod` |
| `KG_LOG_LEVEL` / `KG_LOG_FORMAT` | `WARNING` / `text` | stderr logs: `DEBUG`, `INFO`, `WARNING`, `ERROR`; `text` or `json` (the CLI also takes `--log-level`) |
| `KG_READ_GUARD` | `process` | how document readers run: `process` (a child process with a time and CPU limit, so one bad file fails alone) or `direct` |
| `KG_OCR` | `auto` | text from scans and pictures: `auto` picks Apple Vision on a Mac, else Tesseract, else none; or name `tesseract`, `apple-vision` (macOS) or `none` |
| `KG_OLLAMA_TIMEOUT` / `KG_OLLAMA_RETRIES` | `180` / `2` | seconds one model call may take, and the tries after the first for a failure that may pass (no connection, timeout, 429, 5xx) |
| `KG_PAGE_VLM` | empty | an Ollama vision-language model that reads scanned pages, checked by OCR and falling back to it |
| `KG_VISION_MODEL` / `KG_OLLAMA_URL` | empty / `http://localhost:11434` | an Ollama vision model that reads charts in pictures; empty means off |
| `KG_VECTOR_QUANTIZATION` | `binary` | the Neo4j vector index quantization: `binary` (rescored), `scalar` or `none`; measure it with `docs vector-recall` |
| `KG_EMBED_MODEL` | empty | an Ollama embedding model for chunk search; empty means the local embedding model when `KG_MODELS` allows it, else the hashing embedder |
| `KG_EXTRACT_MODEL` | empty | an Ollama model that extracts entities and relations; empty means the rule extractor |
| `KG_ANSWER_MODEL` | empty | an Ollama model that writes answers from the evidence (every claim is still checked); empty means the extractive writer |
| `KG_OTEL` | `off` | OpenTelemetry spans and metrics for searches and model calls: `off`, `console` (stderr) or `otlp` (spans to a collector) |
| `KG_CONTEXT_MODEL` | empty | an Ollama model that writes a short context for every chunk at ingest (cached); empty means the rule-written line only |
| `KG_JUDGE_MODEL` | empty | an Ollama model, or `hhem` for HHEM-2.1-Open, that judges faithfulness in evaluation; empty means the deterministic lexical judge (also its fallback) |
| `KG_MALWARE_SCANNER` | `auto` | the scan at the front door: `auto` uses ClamAV when `clamscan` is installed, `clamav` requires it (an unscannable file is held), `signature` keeps only the local signature check, `stub` scans nothing (tests) |
| `KG_SPEND_CAP` | empty | a limit in US dollars: `docs ingest` and `docs reingest` stop before they start (exit status 3) when their estimated cost, from the cost per 1,000 pages that earlier ingests measured, is over it; empty means no cap |
| `KG_COMMUNITIES` | `auto` | `auto` and `leiden` group communities with the Leiden algorithm of Neo4j Graph Data Science (memory backend: plain-Python Louvain); `louvain` forces the plain-Python method on Neo4j too |
| `KG_MODELS` | `auto` | `auto` uses the local models when they are installed and downloaded, else the offline fallbacks; `local` requires them; `offline` never loads them |
| `KG_MODELS_DIR` | `.models/` | where `./run.sh models` puts the downloaded model files |
| `KG_MEMBERSHIP` / `KG_MEMBERSHIP_TTL` / `KG_SYNC_CLIENT_ID` | `token` / `30` / `kgpoc-sync` | group changes by token expiry, or `live` from Keycloak with a short cache, read by the service account |
| `KG_API_TLS_CERT` / `KG_API_TLS_KEY` | empty / empty | a certificate and key: the API serves HTTPS |
| `KG_API_HOST` / `KG_API_PORT` / `KG_API_RATE` / `KG_API_TIMEOUT` / `KG_API_MAX_BODY` / `KG_API_CONCURRENCY` | `127.0.0.1` / `18000` / `60` / `30` / `16384` / `2` | the HTTP API: listen address, port, per-user rate, time limit, body limit and parallel questions |
| `KG_AUTH` / `KG_PRINCIPAL_MAP` | `auto` / empty | where the requester comes from (`auto`, `oidc` or `stated`), and an optional file mapping source groups to Keycloak group paths ([sign-in](sign-in.md)) |
| `KG_USER` / `KG_GROUPS` | empty | who is asking, stated and unverified: a user name and a comma-separated list of groups, for `docs ask`, `search` and the evaluations; `--user` and `--group` win over them. Without a user those commands stop with exit status 2 |
| `KG_PII` | `on` | `on` masks personal data (mailboxes, phones, card numbers, IBANs, national ids, and person names with the local models) before any index sees the text; `off` keeps the text as read |
| `NEO4J_BOLT_PORT` / `NEO4J_HTTP_PORT` | `17687` / `17474` | host ports, bound to 127.0.0.1 |
| `JAEGER_UI_PORT` / `OTLP_HTTP_PORT` | `16686` / `4318` | host ports of the Jaeger page and its OTLP/HTTP receiver (`observability` profile) |
| `NEO4J_TEST_URI` / `NEO4J_TEST_BOLT_PORT` / `NEO4J_TEST_HTTP_PORT` | `bolt://localhost:17688` / `17688` / `17475` | throwaway test database |
| `NEO4J_TEST_PASSWORD` | `NEO4J_PASSWORD` | only if the integration tests must use a different password than the container |
| `KG_PASSAGE_STORE` | `neo4j-fulltext` | `neo4j-fulltext`, `file-keyword`, `file-vector` (hashing embedder), `memory-keyword`, `memory-vector` (the two `memory-*` stores need `KG_BACKEND=memory`, because they vanish when the process ends) |
| `KG_BACKEND` | `neo4j` | `neo4j` or `memory` (the memory backend lives for one process, so use `./run.sh offline-demo` for it) |
| `KG_STATE_DIR` | `.state/` | where file passage stores write one JSON file per release |
| `KG_DATA_DIR` | `data/` | folder that holds `datasets/v1` and `datasets/v2` |

Every clone uses the compose project name `kg-neo4j-poc` by default, so two clones would share one container and one demo
volume. `run.sh` stops with a clear message instead of touching a project that another existing folder already owns;
set `COMPOSE_PROJECT_NAME` and different ports in `.env` to run clones separately.

The message only appears while the other clone has containers. The demo volume is named `<project>_neo4j-data`, so after
`./run.sh down` a second clone with the default name finds the same volume, and `./run.sh reset` in either clone deletes
it. A second clone that should keep its own data needs its own `COMPOSE_PROJECT_NAME` before its first `./run.sh up`.
Changing the name of an existing clone starts it on a new, empty volume; the old one stays until `./run.sh reset` is run
under the old name.

The ports avoid 7474 and 7687 on purpose, so the POC does not collide with another local Neo4j. Copy `.env.example`
to `.env` to change them. `run.sh` and `docker compose` both read `.env`; a variable exported in your shell wins over the
file. Use plain `KEY=value` lines. A bad value (a port that is not a number, a short password, a quoted value, an unknown
backend) stops the command with one message that lists every problem and exits with status 2.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/config-precedence-dark.svg">
    <img src="images/config-precedence-light.svg" alt="A setting is read from the shell first, then the .env file, then the built-in default. The result is checked as a whole. If every value is valid the command runs, otherwise it exits with status 2 and lists every problem." width="856">
  </picture>
</p>

## Test suite

<p align="center">
  <img src="images/test-summary.svg" alt="Terminal: ruff, mypy strict, 1646 unit and docs tests and 59 integration tests passing" width="760">
</p>

| Layer | Count | Needs Docker | What it covers |
|---|---|---|---|
| Unit and docs | 1646 | no | readers, extraction, consolidation, validation rules, passages, resolver, pipeline on both datasets, support check, router, every answer status, release manager, fault injection, scorers, file store, CLI, the shared adapter contracts on in-memory and file adapters, every recipe under "Extending it", the layering rules (core code never imports an adapter or driver), `run.sh` behavior (usage first, compose project guard, settings validation, help, exit codes, the verify table, backup and restore) with stand-in `docker` and `uv`, the docs checks (every link, command, test name and setting named in the docs exists, any Mermaid block has a known type, every figure comes in light and dark with a PNG, one icon means one concept, the committed SVGs equal what the code draws and the walkthrough graph equals the saved Cypher results, the badges match the saved results), and the production checks (configuration errors, driver retries and clean close, input limits, exit codes, logging, health, and a rule that no Cypher is built from strings) |
| Integration | 59 | yes (`neo4j-test`, `keycloak-test`, a throwaway `auth-prod` pair); 5 more opt-in tests need a local Ollama | access rules enforced inside Neo4j; real Keycloak tokens checked and forged ones refused, device and PKCE logins, refresh rotation and sign-out, the read-only sync account, a live group removal through the HTTP API; the `auth-prod` profile in production mode on PostgreSQL over HTTPS (discovery, the CA bundle, no plain HTTP, a real token, live membership); the read-only answering account and loopback-only ports; the same graph, passage and registry contracts on Neo4j; constraints and an online full-text index; hostile input; one-transaction writes; repeated writes and schema creation that change nothing; a half-built release that is marked failed and cleaned; health on a real server; wrong-password and unreachable-server handling; the integrity gate; reset after a schema change; Neo4j answers equal in-memory answers; the full release protocol; a Neo4j graph with a separate file passage store; the CLI demo with no driver warnings; the answer-path queries planned with EXPLAIN use indexes |

Coverage: `./run.sh unit` measures `src/kg_poc` with branch coverage and fails below 95% (`fail_under` in `pyproject.toml`);
the unit tests alone reach 95% (94.88%), and `./run.sh integration` appends to the same data, so the combined figure it prints
(the Neo4j adapters included) is 97%.

Static checks: `uv lock --check` (the lock file matches `pyproject.toml`), `ruff check` (rule sets E, F, W, I, B, UP, SIM, RUF, N, ANN, PT, RET, C4, PL, S, T20, ARG),
`ruff format --check`, and `mypy --strict` over `src`, `tests` and `scripts`.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/test-layers-dark.svg">
    <img src="images/test-layers-light.svg" alt="The shared contract tests run against the in-memory and file adapters in the unit tests without Docker, and against Neo4j in the integration tests." width="528">
  </picture>
</p>

Integration tests run against a separate `neo4j-test` container on tmpfs, so `./run.sh test` never touches the demo
database. Latest local results on macOS (Apple silicon, Docker Desktop), 2026-12-04 (IST):

```text
$ uv lock --check       Resolved 132 packages
$ ruff check            All checks passed!
$ ruff format --check   430 files already formatted
$ mypy (strict)         Success: no issues found in 429 source files
unit                    1646 passed, 4 deselected in 91.40s, coverage 95% (95.33%)
integration             59 passed, 5 skipped in 115.55s, coverage 97% with the unit data
total elapsed           317 s
```

Before opening a pull request, run `./run.sh verify`. Optional local hooks (lint, format and types on commit, unit
tests on push) are in [`.pre-commit-config.yaml`](../.pre-commit-config.yaml); see [CONTRIBUTING.md](../CONTRIBUTING.md).

### Unit tests (no Docker)

```bash
./run.sh check
./run.sh unit
```

### Integration scenarios

```bash
./run.sh integration    # starts neo4j-test itself
./run.sh test           # check + unit + integration
```

## Design

The core (`domain`, `ingest`, `answering`, `release`) depends only on the narrow interfaces in `ports.py`. Neo4j, file and
in-memory stores are adapters behind those ports, and `composition.py` is the one place that chooses them. Each class has
one job: `MarkdownTableExtractor` parses, `FragmentConsolidator` merges, `RowInterpreter` maps cells to drafts,
`ContractValidator` decides publish or hold, `PassageSupportChecker` checks one claim against one passage,
`QuestionAnswerer` orchestrates, and each release gate is its own class. The shared suites in `tests/contracts/` define the
behavior every graph store, passage store and registry must have, and they pass on in-memory, file and Neo4j
implementations. `tests/unit/test_architecture.py` keeps the layering in place.

Model and embedding steps sit behind ports with deterministic local defaults: `TableExtractor` (a rule-based parser in
place of a schema-guided model task), `Embedder` (`HashingEmbedder`), `PassageScorer`, `QuestionRouter` and
`AnswerComposer`. A hosted model can implement any of them; the evidence checks stay the same.

### Extending it

Each recipe below is exercised by `tests/unit/test_extension_points.py`, which swaps one piece and runs the real release
flow. `tests/unit/test_architecture.py` keeps the layering honest: core packages never import an adapter, the Neo4j
driver or the composition root.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/extension-points-dark.svg">
    <img src="images/extension-points-light.svg" alt="Five places to swap in your own code: a document reader for a new format, a model-backed table extractor, a validation rule, a hosted embedder for the passage store, and a release gate." width="900">
  </picture>
</p>

- **A model-backed extractor:** implement `TableExtractor.extract(doc, pages) -> list[TableFragment]` and pass it as
  `build_pipeline(extractor=MyExtractor())`. To use it in the app: `build_app(settings, pipeline=build_pipeline(extractor=...))`.
  Consolidation, validation and the support check do not change.
- **A hosted embedding model:** implement `Embedder` and register `"file-myembed": lambda s, _d:
  FilePassageStore(s.state_dir / "passages", EmbeddingScorer(MyEmbedder()))` in `PASSAGE_STORES`, then set
  `KG_PASSAGE_STORE=file-myembed`.
- **A new format:** implement `DocumentReader` (`name`, `suffixes`, `read`) and add it to `DEFAULT_READERS`, or pass
  `build_pipeline(readers=[...])`.
- **A new validation rule:** write `rule(draft) -> list[str]` and pass
  `build_pipeline(validator=ContractValidator([*DEFAULT_RULES, rule]))`. Rows that break it are held with the reason.
- **A new gate:** write a class with `name` and `run(release_id) -> CheckResult`, then pass a factory:
  `build_app(settings, extra_checks=[lambda build, dataset_dir: MyGate()])`. A failing blocking gate stops activation.
- **A new faithfulness judge:** write a class with `name` and `supported(claim, evidence) -> bool`, register
  `"myjudge": lambda settings: MyJudge()` in `NAMED_JUDGES` (`wiring/docint_qa.py`), then set `KG_JUDGE_MODEL=myjudge`.
  The shared checks in `tests/contracts/judge_contract.py` are the ones the built-in judges pass.
- **A new OCR engine:** implement `OcrEngine` (`name`, `available`, `read(png) -> list[OcrLine]`), add it to
  `OCR_ENGINES` (`wiring/docint_ingest.py`) and its name to the accepted `KG_OCR` values in `config.py`. The
  `KG_PAGE_VLM` page reader wraps any engine; `tests/contracts/ocr_engine_contract.py` checks both.
- **Another tracer:** implement `RetrievalTracer` (`retrieval(top_k, mode)`, a context manager around one search) and
  pass it to `SearchService`. The wiring passes `Telemetry`, so the search core never imports OpenTelemetry.
- **A new domain:** the domain words live in `domain/` and `ontology.py`; the release, evidence and answering
  machinery does not depend on cooking.

## Project layout

```text
kg-neo4j-poc/
  run.sh                     entry point for every command
  docker-compose.yml         neo4j (demo volume) and neo4j-test (tmpfs, profile "test"); Keycloak in the profiles auth-dev, auth-prod (with PostgreSQL) and auth-test; Jaeger in the profile observability; images pinned by digest, limits, health checks
  deploy/tls/                compose.tls.yml: the optional overlay that requires TLS on Bolt (certificates from ./run.sh tls-certs)
  deploy/scan/               trivyignore.yaml: image findings ./run.sh scan-images accepts, each with a reason and an expiry
  deploy/keycloak/           kgpoc-realm.json: the realm, its groups, made-up demo users, the kgpoc-cli and kgpoc-sync clients
  pyproject.toml, uv.lock    Python 3.12, uv, ruff, mypy strict, pytest
  .github/                   FUNDING.yml (the Sponsor button), ISSUE_TEMPLATE/, pull_request_template.md and workflows/ci.yml (check and unit)
  SECURITY.md                how to report a security problem
  .pre-commit-config.yaml    optional local hooks: ruff, mypy, unit tests, and read-only checks (large files, private keys, merge markers, YAML, TOML and JSON) pinned by commit
  .editorconfig, .gitattributes  UTF-8, LF line endings and indentation for every editor and checkout; binary formats marked binary
  backups/                   volume backups from ./run.sh backup (ignored by git)
  examples/one-pdf/          the sample PDF, its second version, the gold files, the Cypher queries and the real output of docs/one-pdf-journey.md
  examples/walkthrough/      the small sample set for docs/walkthrough.md: toaster-v1/, toaster-v2/, queries/, output/ (real output of every step)
  data/datasets/
    v1/  catalog.csv, vocabulary.json, golden.json, manuals/ (2 Markdown, 1 PDF, 1 PNG)
    v2/  same, with manual MAN-600 version 3 (one temperature changes)
  data/docint/               the document corpus: corpus/ (with manifest.json and its access rules), types/ (one file per type), gold/ (golden questions), redteam/cases.json, vocabulary.json
  src/kg_poc/
    domain/                  pure model: entities, evidence, UseInstruction, ontology contract, answers, releases
    ports.py                 every interface the core depends on
    ingest/                  catalog, dataset source, acquire, readers/, extract/, interpret, validate, passages, pipeline
    adapters/                Neo4j graph, passages, registry, health probe and connection; the document stores, search, entities, communities and Leiden (neo4j_*.py); docint/ (OCR, ClamAV, Ollama, the local embedding, re-ranking and name models); in-memory ones; clocks
    docint/                  the document layer: corpus, front door, readers, chunking, masking, access rules and scopes (access.py), graph, search, answers (qa/), operations (ops/, including the spend cap)
    retrieval/               keyword and embedding scorers, in-memory and file passage stores
    answering/               router, release pinning, name resolution, one handler per intent, support check, evidence joiner, composer
    release/                 gates, fault injectors, candidate builder, switcher, release manager
    composition.py           composition root: picks the adapters (Neo4j or in-memory) and builds the App
    config.py                validated settings (one error lists every problem)
    logging_config.py        stderr logging, text or JSON
    telemetry.py             OpenTelemetry spans and metrics: off, console or otlp (KG_OTEL)
    tls.py                   the local CA and certificate behind ./run.sh tls-certs
    auth/                    who is asking: token checks, the principal map, group freshness, the requester (no network)
    api/                     the HTTP API: bearer tokens, limits, the same access guard
    wiring/                  builders per area (document intake, graph, search, answers, operations, sign-in, the HTTP API, first slice)
    cli/                     the command line: __init__.py (parser and dispatch), release.py, docs.py, ops.py, auth.py, requester.py, serve.py, args.py, failure.py
    presenters.py, demo.py
  tests/
    contracts/               shared contracts (graph, passages, registry, document store, entity store, chunk search, community store, faithfulness judge, OCR engine)
    unit/, docs/             1646 tests, no Docker (unit/ includes test_extension_points.py, test_architecture.py, test_run_script.py and test_production_readiness.py; docs/ holds the docs checks test_docs.py, test_docs_accuracy.py, test_figures.py and test_walkthrough.py)
    integration/             59 tests against neo4j-test, keycloak-test and a throwaway auth-prod pair (includes test_production.py, test_keycloak.py and test_keycloak_prod.py)
  scripts/
    make_sample_files.py     regenerates the sample PDF and PNG (reproducible hash)
    render_snapshots.py      terminal snapshots and findings tables from saved results
    render_diagrams.py       logo, social preview and every section figure (light and dark SVG, 2x PNG)
    render_release_graph.py  release-graph and sample-graph figures from a live Neo4j query (light and dark SVG, 2x PNG)
    visuals/                 shared drawing kit: palette, Tabler icons by concept, outlined Inter text, cards and arrows
    check_mermaid.sh         validate every Mermaid block in the docs with mermaid-cli
    capture_readme_evidence.sh  recapture walkthrough output and redraw images
    capture_walkthrough.sh   run docs/walkthrough.md from a clean database and save the real output of each step
    capture_sign_in.sh       run docs/sign-in-walkthrough.md against the local Keycloak and save the real output (sign_in_probe.py, keycloak_browser.py, sync_sign_in.py)
    walkthrough_trace.py     joins the manual file and the saved runs (passage ids, instruction ids, lines) for one end-to-end trace
    render_walkthrough_document.py  the manual as a page image, with and without the evidence lines marked
    sync_walkthrough.py      copies saved outputs and generated tables into docs/walkthrough.md
    localenv.py              reads ports and credentials from the environment, then .env, as run.sh does
    capture_flow.sh          run the document flow of docs/flow/ on one real sample and save every step's output (flow_probe.py, flow_steps.py, flow_steps_content.py, flow_views.py, sync_flow.py)
    capture_one_pdf.sh       run the journey of docs/one-pdf-journey.md on one PDF and save every step's output (one_pdf_probe.py, sync_one_pdf.py)
    capture_flow_browser.py, capture_one_pdf_browser.py, capture_walkthrough_browser.py  Neo4j Browser screenshots from the live database, in one style (browser_style.py) with node and relationship counts (view_counts.py)
    make_docint_samples.py   the sample file of every document type in data/docint/types/ (docint_builders.py, docint_pdf_builders.py)
    make_one_pdf_sample.py   the one-PDF sample and its second version, reproducible bytes
    make_one_pdf_pages_image.py  the four pages of the one-PDF sample side by side, light and dark
    make_flow_step_sample.py  the one-page PDF of the content-extraction step guides
    render_walkthrough_terminals.py  the walkthrough's key terminal steps as images, from the saved output
    section_checklist.py     checks that every section of every workflow document is complete and prints the checklist
    restore_drill.sh         proves a backup brings the data back (back up, change, restore, check); its output is in production-readiness.md
  assets/vendor/             Tabler Icons (MIT), Inter and JetBrains Mono (SIL OFL) with their licenses
  docs/
    README.md                the documentation index: every page below, grouped by what you want to do
    reference.md             this page: quick start, commands, configuration, tests, layout, troubleshooting and production readiness
    research/                knowledge-graph-challenges.md: the problems teams report and how this proof of concept covers each
    walkthrough.md           one small use case end to end, step by step, with real output
    use-case.md              the use case in full: problem, data, demo questions, release story, real-domain mapping
    design-notes.md          why this example, scope decisions, coverage, technical findings
    operations.md            configuration, logging, health, backup and restore, upgrades, security notes, the weekly routine
    document-walkthrough.md  the document flow end to end: ANSWER, WARNING, PARTIAL and a decline, with real output
    flow/                    seven step-by-step guides, one per stage of the target architecture, with real input and output
    cli.md                   every command and option (generated from the parser, checked by a test)
    configuration.md         every environment variable with its default and accepted values (checked by a test)
    troubleshooting.md       what each error message and each held file means, and the fix
    glossary.md              the terms used in the docs and code, with where to find each one
    architecture.md          which package implements which stage, and the layering rule
    rollout.md               rollout phases 0 to 4, the four gates, the 17-decision register
    infrastructure.md        hosting pieces, scaling, cost, short answers, what could not be confirmed
    protection.md            malware scan, access rules enforced on every question, personal data, the OWASP mapping and the red-team set
    answers.md               the answer ladder, the router paths and the checks on every claim
    stage-checklist.md       every box of the seven stages with its code, command and test
    document-types.md        every file type, its reader and its test
    one-pdf-journey.md       one PDF in thirteen stages: scan, parse, chunk, embed, extract, resolve, load, view, retrieve, answer, evaluate, update
    entity-graph.md          ontology, extraction, merging and the review queue
    ontology-migration.md    changing the ontology of a live graph: RELATED_TO located_in to LOCATED_IN, step by step
    communities.md           communities and their reports
    search.md                keyword, vector, hybrid and rerank search
    running.md               audit, gaps, feedback, metrics, canaries, regressions, deletes and re-ingest
    design-mapping.md        the seven steps of the production design mapped to the POC stages
    production-readiness.md  what is production-grade today, what a deployment would swap, and a checklist
    sign-in.md               Keycloak through Docker Compose, the logins, token checks, group mapping and freshness, the API
    sign-in-walkthrough.md   ten steps with real output: four users, a removal mid-session, a rights change, the audit trail
    graph-views.md           the Neo4j Browser views of the inserted graph and how to open them
    overview.md              the project in depth: use case, architecture and saved results
    images/                  README figures (light and dark SVG with 2x PNG), terminal snapshots, Neo4j Browser pictures (light and dark),
                             and social-preview.png (upload it under Settings, Social preview)
  results/
    sample-demo-output.txt   full `./run.sh demo` output from the captured run
    summary.json             parsed numbers used by the terminal snapshots and findings tables
    findings.md              the findings tables shown in the project reference (generated, checked by a test)
    r0001-convection-graph.json  live query used to redraw the release graph
    walkthrough/             per-command excerpts used by the snapshots
    eval/                    saved `docs ask-eval` and `docs answer-baseline` runs on the sample and one-PDF corpora
```

## Troubleshooting

| Symptom | Fix |
|---|---|
| `port 17687 is already in use` | another process holds the port: `NEO4J_BOLT_PORT=27687 ./run.sh up` (export the same variable for later commands) |
| `neo4j did not become healthy` | `./run.sh logs`; on low-memory machines lower the heap in `docker-compose.yml` |
| `error: invalid settings in .env or the environment` | the message lists each problem (port, password length, quotes, project name); fix the lines it names |
| `error: invalid settings:` from the CLI | same idea for `KG_*` and `NEO4J_*` values; see [Configuration](#configuration) |
| `uv.lock does not match pyproject.toml` | run `uv lock` and commit the result |
| `./run.sh health` says NOT ready | the lines marked FAIL name the fix: no release yet means `./run.sh seed`, missing schema means `./run.sh up` |
| `compose project 'kg-neo4j-poc' already belongs to <folder>` | another clone owns the containers and volume; set `COMPOSE_PROJECT_NAME=<unique name>` and different ports in `.env`, or run `./run.sh down` in the other clone |
| `neo4j is not running. Run ./run.sh up first.` | start the container, or use `./run.sh offline-demo` |
| `error: cannot reach Neo4j at ...` | the CLI could not connect; check `./run.sh status` and `NEO4J_URI` |
| `cannot reach Neo4j at ... (AuthError)` | the password in your shell or `.env` does not match the one the container was first created with; `./run.sh reset` recreates it |
| `./run.sh verify` ends with FAIL | open the log named in the detail column (`results/verify/<n>-<stage>.log`); a stage after a failed `reset+up` shows SKIP |
| `evidence_unavailable` on every question | no release is active yet: `./run.sh seed` |
| ports or password changed in `.env` but commands still use the old ones | `run.sh` reads `.env`; check the file has plain `KEY=value` lines and no variable is exported in your shell |
| integration tests fail to connect | `./run.sh integration` starts `neo4j-test`, `keycloak-test` and a throwaway `auth-prod` pair itself; check ports 17688, 18081 and 18082 are free |

## Production readiness

This is a local proof of concept. It is built so that the parts that cost the most to retrofit (configuration, failure
handling, idempotent writes, reproducible builds) are already right, and so that the gaps are listed instead of
hidden. The details of each "does" cell are in the [operations guide](operations.md); the checklist with honest statuses and the swaps a deployment needs are in [production readiness](production-readiness.md).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/production-gap-dark.svg">
    <img src="images/production-gap-light.svg" alt="This proof of concept compared with what a real deployment adds: a secret manager, per-service roles, TLS, metrics and alerts, off-site backups with restore drills, and a replicated cluster." width="900">
  </picture>
</p>

| Area | What the POC does | What a real deployment still needs |
|---|---|---|
| Configuration and secrets | Settings are validated at start and every problem is listed at once; ports, project name and password length are checked before Docker starts; the development password is refused for any non-local Neo4j; `.env` is git-ignored; secrets are never logged | A secret manager or orchestrator secrets, rotation, and a separate configuration per environment |
| Authentication and permissions | One Neo4j user (Community edition has no roles), so answers run read-only through `Neo4jReadOnlyRunner` (a tested driver and application rule); containers bind to 127.0.0.1; `no-new-privileges` | Per-service identities, a read-only role for answering and a publisher role for releases (Enterprise or Aura), SSO, and per-manual access control applied before retrieval |
| Transport security | Plain Bolt on the loopback interface by default; an optional TLS profile (`./run.sh tls-certs`, Bolt with TLS required, the API over HTTPS); a warning for a non-local URI without TLS | `bolt+s://` or `neo4j+s://` with certificates for every hop, and network policy around the database |
| Logging and tracing | Leveled logs on stderr, text or JSON, with release lifecycle events; request ids on the API; OpenTelemetry spans and token metrics to the console, or spans to an OTLP collector such as the Jaeger profile (`KG_OTEL`); one-line errors with a stable exit status | Central log shipping, an OTLP collector for the spans, retention policy, and audit logging of who published or rolled back |
| Monitoring and alerting | `./run.sh health` (server, database, schema, active release), a Docker healthcheck, and `GET /metrics` on the API (requests, durations and answers per rung, in the Prometheus text format) | A metrics server that scrapes `/metrics`, release age, dashboards, alerting and on-call, and a synthetic question that runs on a schedule |
| Connection handling | Timeouts, a connection lifetime, start-up retries with backoff, managed transactions that retry transient errors, drivers closed on every path | Pool sizing from load tests, circuit breaking, and a request deadline |
| Data integrity | Unique constraints, idempotent `MERGE` writes, a failed build is marked failed and cleaned, six release gates, a pointer switch in one transaction, rollback | Concurrent-publisher locking (release ids come from a count today), and a reconciliation job that finds orphaned artifacts |
| Injection and input | Parameterized Cypher only (a test enforces it), full-text input reduced to plain terms, length and format limits on every CLI argument | The same limits at an API boundary, rate limiting, and a review of any query added later |
| Reproducibility | `uv.lock` enforced (`--locked` and `uv lock --check`), image pinned by digest, Python 3.12 pinned in `pyproject.toml` | Image scanning, a software bill of materials, and a scheduled dependency and image update process |
| Backup and recovery | `./run.sh backup` and `restore` of the data volume, rebuild from `data/` with `seed`, documented upgrade and rollback | Off-machine and off-site backups, tested restore drills, Enterprise online backup, and recovery time and point objectives |
| Availability | One container with `restart: unless-stopped` and a 60 s clean stop | A cluster (Enterprise or Aura) across zones, rolling upgrades, and a stateless service tier behind a load balancer |
| Scaling and capacity | Resource limits (1.5 GB, 2 CPUs); a 4-manual dataset | Load tests, sizing, per-release index isolation instead of a top-10,000 post-filter, batch ingestion workers, and cost controls for large manuals |
| Delivery pipeline | A light CI job (`check` and `unit` on Linux, no Docker) on pull requests and `main`; `./run.sh verify` runs every gate locally and prints a PASS/FAIL table; coverage floor of 95% | The same stages (`check`, `unit`, `integration`, `verify`) run by the team's own pipeline elsewhere, signed images, and protected branches |
| Product scope | Seven instructions, deterministic extraction, no model calls | Real extraction quality measurement, OCR and layout models, unit conversion, time validity of manuals, and human review tooling (see [Limits](#limits)) |

## Limits

- **Made-up data, tiny scale.** Four manuals, seven published instructions. No accuracy, latency or cost claim is
  made, and none should be inferred.
- **Deterministic stand-ins for model steps.** The table extractor only reads pipe tables whose header matches the
  contract. It does not interpret free text, charts or images. The PDF reader uses the embedded text layer, so scanned
  pages and complex layouts are reported, not read. There is no OCR and no multimodal page model.
- **The passage store is Neo4j full-text by default.** It is a separate artifact reached only through the passage
  ports, but it shares the server with the graph. Full-text `SEARCH` in Cypher 25 has no inner filter, so the release
  and manual-version filter is applied to the top 10,000 hits; a production index needs per-release isolation or a
  store that filters first. `file-keyword` and `file-vector` give a genuinely separate store.
- **Release isolation by property.** Neo4j Community has one user database, so releases are separated by a
  `release_id` property that every query filters on, and old releases take space until discarded.
- **Units are not converted.** The contract accepts °C only; a °F row is held for review rather than converted.
- **Not modeled yet in the appliance slice:** permissions before retrieval (the document corpus has them, see
  [protection](protection.md)), time validity of a manual version, withdrawal and correction
  propagation, answer caches, the separate documents a manual can refer to, and a reviewed merge workflow for entity
  resolution.
- **A CLI and one small API process, not a scaled service.** Each request resolves the active pointer once and passes
  that release id to every read, which is the property the design needs. `./run.sh api` serves questions over HTTP from
  one process with a concurrency limit; there is no load testing or pool tuning, and two people publishing at the same
  moment are not coordinated beyond the unique constraint on the release id.

## Cleanup

> [!WARNING]
> `./run.sh reset` deletes the demo volume and `.state/` (it keeps `.state/keycloak-tls`). Back up first with `./run.sh backup` if you want to keep it.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/cleanup-states-dark.svg">
    <img src="images/cleanup-states-light.svg" alt="The states of the local Neo4j. Up makes it running. Down makes it stopped, with the data kept. Reset from running or stopped deletes the data and leaves it clean. From clean, up starts it again and seed loads data. Removing the image is optional." width="776">
  </picture>
</p>

```bash
./run.sh down     # stop containers, keep the demo volume
./run.sh reset    # stop containers, delete the demo volume and .state/ (`./run.sh verify` also does this first)
rm -rf backups    # optional: saved volume backups, if you made any
docker image rm neo4j:2026.10.2-community-trixie   # optional, frees about 670 MB
```
