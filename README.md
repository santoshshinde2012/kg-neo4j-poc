<div align="center">

<h1>Graph Plus Documents: A Local Neo4j Proof of Concept</h1>

<p><strong>A Neo4j graph finds which appliances, foods, modes and manual versions connect. Manual passages say what the manual states. Every answer is checked against a passage that supports it, says what is missing when it cannot, and comes from one validated release that can be rolled back.</strong></p>

<p>
<img alt="Python 3.12" src="https://img.shields.io/badge/python-3.12-3776AB?logo=python&logoColor=white">
<img alt="Neo4j 2026.10.2 Community" src="https://img.shields.io/badge/neo4j-2026.10.2%20community-4581C3?logo=neo4j&logoColor=white">
<img alt="neo4j driver 6.4" src="https://img.shields.io/badge/neo4j%20driver-6.4-4581C3">
<img alt="Lint: ruff" src="https://img.shields.io/badge/lint-ruff-261230">
<img alt="Types: mypy strict" src="https://img.shields.io/badge/types-mypy%20strict-2A6DB2">
<img alt="Tests: 151 unit and 21 integration passing" src="https://img.shields.io/badge/tests-151%20unit%20%2B%2021%20integration%20passing-2EA44F">
<img alt="Offline: no API keys" src="https://img.shields.io/badge/offline-no%20API%20keys-555">
<img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-lightgrey">
</p>

<p><a href="https://buymeacoffee.com/santoshshin"><img alt="Buy Me a Coffee" src="https://img.shields.io/badge/Buy%20Me%20a%20Coffee-support-FFDD00?logo=buymeacoffee&logoColor=black"></a></p>

</div>

> **Made-up data only.** Every appliance, model number, manual and setting here is invented ("Home Oven 600",
> "Compact Oven 450", "Air Fryer 300"). No real brand or product is used, and nothing here is cooking advice.

## Contents

1. [The use case](#the-use-case)
2. [Why this exists](#why-this-exists)
3. [Architecture](#architecture)
4. [What it proves](#what-it-proves)
5. [Results at a glance](#results-at-a-glance)
6. [Quick start](#quick-start)
7. [Commands](#commands)
8. [Configuration](#configuration)
9. [Test suite](#test-suite)
10. [Design (SOLID)](#design-solid)
11. [Project layout](#project-layout)
12. [Troubleshooting](#troubleshooting)
13. [Production readiness](#production-readiness)
14. [Limits](#limits)
15. [Cleanup](#cleanup)
16. [Related reading](#related-reading)
17. [Cite or reference](#cite-or-reference)
18. [License and support](#license-and-support)

More documents: [the use case in full](docs/use-case.md), [design notes](docs/design-notes.md),
[operations guide](docs/operations.md), [contributing](CONTRIBUTING.md).

## The use case

**The problem.** Many products have many manuals, and one question rarely has one answer. "At what temperature can I
cook chicken wings in convection mode?" depends on the model, the region the manual was written for, the accessory
in use, the mode, and the footnote on that table row. Manuals are also revised, so yesterday's correct number can
become today's wrong one. A system that answers confidently without proof, guesses missing context, or serves a stale
number is worse than no system.

<p align="center">
  <img src="docs/images/use-case.png" alt="A question goes to graph facts, manual text, an evidence check and a cited answer, with side exits for missing context, an ambiguous name and nothing found; a new manual becomes a candidate, passes six gates, goes live and can be rolled back" width="900">
</p>

**The approach.** The graph says what is connected (which appliance lists which food in which mode, in which manual
version). The passages say what the manual states (the exact text, page and footnote). An answer is shown only when
its passage supports it. Otherwise the system asks for the missing context, shows an ambiguous name instead of
guessing, or says there is no evidence. New manual versions become a numbered release that is validated beside the
live one, switched on in one step, and rolled back in one step.

**The example.** Four made-up appliances, each chosen to show one situation:

| Appliance | What it shows |
|---|---|
| Home Oven 600 | footnotes tied to a row; a revised manual that changes 200 °C to 190 °C |
| Compact Oven 450 | a PDF table that continues on the next page; two accessories with two temperatures |
| Air Fryer 300 | rows that fail the rules and are held for review; a recipe "still being tested" with no setting |
| Steam Oven 700 | a scanned image that is reported as unsupported, never silently skipped |

The seven demo questions show a graph answer, missing context, a cited temperature, a document answer, a table across
pages, missing evidence and an ambiguous name. The release story shows R0001 (200 °C), a stale R0002 that fails its
checks and never goes live, R0003 (190 °C), and a rollback. The full walkthrough, with every question and result, is in
[docs/use-case.md](docs/use-case.md), including how the same pattern maps to regulated product labels.

## Why this exists

"Which appliances can cook chicken wings in convection mode, and at what temperature?" sounds like one question. It
is two.

- **Which** is a relationship question: which appliances, foods, modes and manual versions are connected. Vector
  search can return a passage that *sounds* relevant without establishing that this appliance lists this food in this
  mode, or that the passage comes from the current manual version.
- **What does it say** is a document question: the temperature, its unit, the cook time, the accessory and the
  footnote that qualifies it. Flattening that into graph properties loses the conditions. Flattening it into separate
  appliance-to-food and appliance-to-mode edges can combine rows that never belonged together.

Getting both right raises harder problems than "use a graph and RAG":

1. A graph result and a passage can disagree. A citation helps only if it supports *this* claim.
2. An empty graph result means "no extracted instruction", not "the manual says no".
3. A temperature depends on context (region, accessory). Without it, the honest answer is the conditional manual
   entries, not a guessed number.
4. A short name can match more than one entity. Guessing hides the conflict.
5. The published graph can drift from the current manuals. A bad release must fail validation and stay off the
   pointer, and a good one must be reversible.

This project answers those questions with a local Neo4j graph, a separate passage store, six release gates and a
walkthrough you can run on a laptop. No API keys are required after the image pull.

## Architecture

Catalog and manuals are read into one candidate release. Valid rows become use-instruction nodes in the graph.
Passages go to a separate store. Six gates decide whether the candidate can become the active pointer. A question is
then answered only against that pinned release: names are resolved, Cypher walks the graph, passages are searched,
and a support check decides what can be stated.

<p align="center">
  <img src="docs/images/architecture.png" alt="Build-a-release flow into six gates and an active pointer, then the question-to-answer path" width="900">
</p>

Each box is a small class behind a port in `src/kg_poc/ports.py`. `src/kg_poc/composition.py` is the only module that
names concrete classes. The figure is drawn by `scripts/render_diagrams.py` (SVG plus PNG), which also draws the use-case figure above.

### Graph model

The use instruction is the intermediary node, so a temperature can never be combined with a food from another row.

<p align="center">
  <img src="docs/images/graph-model.png" alt="Use instruction linked to appliance, food, mode and manual, with alias and feature lookup nodes" width="820">
</p>

- Every node carries `release_id`. Composite uniqueness constraints such as `(release_id, id)` and
  `(release_id, assertion_id)` keep re-runs idempotent and let a candidate sit beside the live release.
- The permitted relationships, their direction, required fields, allowed units and plausible temperature bounds live
  in one module, `src/kg_poc/domain/ontology.py`. The graph integrity gate fails a release that uses any other
  relationship type.
- `Alias` is a lookup aid for name resolution, not domain meaning. A shared alias points at two entities, so ambiguity
  is a query result instead of a silent choice.

The same Chicken wings / Convection subgraph in release R0001, drawn from a live Bolt query of the
running database. Nodes and relationship lines are rendered by `scripts/render_release_graph.py`. A
captured query result is saved at `results/r0001-convection-graph.json` so the figure can be redrawn
offline with `--from-json`.

<p align="center">
  <img src="docs/images/release-graph.png" alt="Chicken wings in Convection mode for release R0001, with use instructions linked to appliances, manuals, food and mode" width="900">
</p>

A real Neo4j Browser view of that same query, captured after the walkthrough below. The screenshot
shows the query, the result counts and the node layout. Relationship strokes often do not appear in a
headless capture of the Browser WebGL canvas, so the figure above is the one that shows the edges.

<p align="center">
  <img src="docs/images/neo4j-browser.png" alt="Neo4j Browser view of the Chicken wings in Convection query for release R0001, showing nodes and result counts" width="900">
</p>

Regenerate the diagram figures with `uv run python scripts/render_diagrams.py` and
`uv run python scripts/render_release_graph.py`. Recapture the Browser screenshot against a running
demo database with `uv run --with playwright python scripts/capture_neo4j_browser.py` (uses the
installed Chrome channel at http://127.0.0.1:17474/browser/).

### Release protocol

```mermaid
%%{init: {"theme": "base", "themeVariables": {"fontFamily": "Inter, Arial, sans-serif"}}}%%
stateDiagram-v2
  [*] --> candidate: build beside the live release
  candidate --> validated: all blocking gates pass
  candidate --> failed: any blocking gate fails
  validated --> active: switch (one transaction moves the pointer)
  active --> retired: another release is switched in
  retired --> active: rollback or switch
  failed --> discarded: discard (artifacts deleted)
  retired --> discarded: discard
```

| Gate | Blocking | Checks |
|---|---|---|
| `document-coverage` | yes | every catalog document was read or explicitly reported unsupported |
| `review-queue` | no | how many rows were held and why, so the queue is visible at release time |
| `graph-integrity` | yes | counts written equal counts built, no instruction missing a relationship, contract relationship types only |
| `evidence-alignment` | yes | every published assertion is supported by a passage with the same evidence identity in this release |
| `retrieval-visibility` | yes | every document read is queryable in the candidate passage index (verified separately from the write) |
| `golden-questions` | yes | the dataset's reviewed questions return the expected status, appliances and temperatures against the candidate |

This is an application release protocol, not a transaction across stores. Candidates are invisible because every read
is scoped by a pinned release id. A release whose artifacts are not readable in every store cannot be switched in, and
a request whose pinned release becomes unreadable returns `evidence_unavailable` instead of mixing releases.

## What it proves

| Claim | What you see in the demo | Test |
|---|---|---|
| Graph answers "which", passages answer "what it says" | Chicken wings in Convection lists Compact Oven 450 and Home Oven 600; the temperature comes from the cited row | `test_which_question_is_answered_from_the_graph_with_citations`, `test_full_context_joins_graph_and_passage` |
| A claim is withheld when the passage does not support it | A stale 200 °C fact against a 190 °C passage fails `evidence-alignment` (6/7) and is not activated | `test_failed_candidate_never_becomes_active` |
| Empty graph is not "the manual says no" | Whole chicken in Rotisserie returns `no_extracted_assertion`, with a "Recipes in testing" lead | `test_empty_graph_result_offers_leads_not_an_answer` |
| Missing context is asked for, not guessed | The rate question without region and accessory returns `needs_context` and the conditional rows | `test_temperature_needs_region_and_accessory_before_it_is_stated` |
| Ambiguous names stay visible | "Chicken" returns `ambiguous_name` with FOOD-CHICKEN-WINGS and FOOD-WHOLE-CHICKEN | `test_ambiguous_and_unknown_names_are_never_guessed` |
| Cross-page table, footnote kept | A PDF table continued on page 2 is merged only if compatible; Toast in Grill is 230 °C with F1 from page 2 | `test_cross_page_pdf_row_keeps_the_footnote_from_the_next_page` |
| Unsupported formats are reported | A scanned PNG manual is listed as unsupported, never counted as extracted | `test_v1_build_publishes_valid_rows_and_reports_everything_else` |
| Candidate, validate, switch, rollback | Six release gates; a failed candidate never serves; the pointer switches in one transaction; rollback restores the last good release | `test_full_flow_and_release_protocol_on_neo4j` |
| Store substitutability | One contract suite runs against in-memory, file and Neo4j adapters; Neo4j answers equal in-memory answers | `test_contracts_in_memory.py`, `test_neo4j_adapters.py`, `test_neo4j_answers_match_in_memory_answers` |
| Every extension point is a swap, not an edit | A new reader, extractor, validation rule, passage store, embedder and release gate each run through the real release flow | `tests/unit/test_extension_points.py` |
| Core code never imports an adapter | Only `composition.py` names Neo4j, file or in-memory classes | `test_core_modules_import_no_adapter_driver_or_composition`, `test_only_the_composition_root_names_concrete_adapters` |
| Hostile input is data | Cypher and Lucene syntax in names and topics returns `unknown_name` and changes nothing | `test_hostile_input_is_data_not_query` |

## Results at a glance

Numbers are from a clean run on 2026-11-29 (IST), saved in `results/sample-demo-output.txt` and
`results/walkthrough/`. The pass or fail outcome is stable across reruns. Created-at timestamps in the
command output are in UTC.

<table>
  <tr>
    <td width="50%" align="center" valign="top">
      <img src="docs/images/findings-release-gates.png" width="420" alt="Release gates for R0001, R0002 and R0003"><br>
      <sub><b>R0002 (stale temperature) failed</b> evidence-alignment 6/7 and golden-questions 5/7, and was not activated. R0001 and R0003 passed all six gates.</sub>
    </td>
    <td width="50%" align="center" valign="top">
      <img src="docs/images/findings-demo-questions.png" width="420" alt="Statuses of the seven demo questions against R0001"><br>
      <sub><b>Seven questions against R0001:</b> answered, needs_context, answered, answered, answered, no_extracted_assertion, ambiguous_name.</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center" valign="top">
      <img src="docs/images/findings-ingest.png" width="420" alt="v1 published instructions, passages, held rows and unsupported files"><br>
      <sub><b>Dataset v1 published</b> 7 use instructions and 22 passages, held 3 rows for review, and reported 1 unsupported scan.</sub>
    </td>
    <td width="50%" align="left" valign="top">
      <b>Headline numbers</b>
      <ul>
        <li>R0001 (v1): all 6 gates PASS, activated; Home Oven 600 convection is 200 °C</li>
        <li>R0002 (v2, <code>stale-temperature:HO-600:200</code>): evidence-alignment FAIL 6/7, golden-questions FAIL 5/7, not activated</li>
        <li>R0003 (v2): all 6 gates PASS, activated; Home Oven 600 convection is 190 °C</li>
        <li>Rollback restored R0001 (was R0003) and the 200 °C answer</li>
        <li>Ingest of v1: 3 manuals read, 1 unsupported PNG, 3 rows held, 1 catalog/manual name warning</li>
        <li>Tests: 151 unit in 5.29 s and 21 integration in 25.32 s, 80 s end to end; coverage 91% (unit) and 96% (with integration); ruff and mypy strict clean on 89 files</li>
      </ul>
    </td>
  </tr>
</table>

<details>
<summary>Full results table</summary>

| Step | Observed |
| --- | --- |
| Ingest v1 | 3 documents read (`MAN-600@2`, `MAN-450@1`, `MAN-300@1`). 1 unsupported: `MAN-700@1` (`.png`, no reader). 3 held: 400 °F unit, missing footnote F2, mode `Dehydrate`. 1 warning: manual names "AirFryer 300", catalog names "Air Fryer 300" |
| R0001 gates | All 6 PASS. Counts: 7 instructions, 22 passages, 3 held, 1 unsupported. Activated (previous: none). Document SHAs: MAN-300@1 `346056231b54`, MAN-450@1 `923461431692`, MAN-600@2 `bab3482e027a` |
| Q1 Which, no rate | `answered` (R0001). Compact Oven 450 (Baking tray and Wire rack) and Home Oven 600 |
| Q2 Rate, no context | `needs_context` (R0001). Conditional rows plus missing `region` and Compact Oven 450 `accessory` |
| Q3 Rate, region and accessory | `answered` (R0001). Compact Oven 450 210 °C, Wire rack; Home Oven 600 200 °C, Wire rack, F1 preheat 10 minutes |
| Q4 What the manual says | `answered` (R0001). Cleaning passage from MAN-600@2 p.1: damp cloth, no abrasive pads |
| Q5 Cross-page PDF row | `answered` (R0001). Compact Oven 450 Toast / Grill 230 °C, F1 preheat 5 minutes, MAN-450@1 p.2 |
| Q6 Empty graph result | `no_extracted_assertion` (R0001). Lead passage: "Recipes in testing. Whole chicken in Rotisserie mode is still being tested." |
| Q7 Ambiguous name | `ambiguous_name` (R0001). 'Chicken' matches FOOD-CHICKEN-WINGS and FOOD-WHOLE-CHICKEN |
| R0002 fault | `stale-temperature:HO-600:200` against v2 (passage states 190 °C). evidence-alignment FAIL 6/7, golden-questions FAIL 5/7. Not activated; R0001 stayed active |
| R0003 v2 | All 6 PASS, activated (previous: R0001). Home Oven 600 convection is 190 °C. MAN-600@3 sha256 `b5f3ce933c2e` |
| Rollback | `active release: R0001 (was R0003)`. Home Oven 600 convection is 200 °C again |
| Offline demo | Exit 0, empty stderr, same walkthrough on in-memory adapters |
| Quality gates | `ruff check` all passed; `ruff format --check` 89 files already formatted; `mypy --strict` no issues in 89 source files; 151 unit passed in 5.29 s; 21 integration passed in 25.32 s; coverage 91% (unit) and 96% (unit plus integration); total elapsed 80 s |

</details>

The images are drawn by `scripts/render_snapshots.py` from `results/sample-demo-output.txt` and
`results/walkthrough/`, with no typed-in numbers. Regenerate them after a new run with
`uv run --with pillow python scripts/render_snapshots.py`. To recapture command output first, run
`scripts/capture_readme_evidence.sh` against a seeded demo database.

## Quick start

### Prerequisites

| Tool | Version tested | Notes |
| --- | --- | --- |
| Docker Desktop (or Docker Engine with Compose) | 4.93.0 (Engine 29.8.1, Compose v5.5.1) on macOS Apple silicon | About 1 GB of free memory for the Neo4j container |
| [uv](https://docs.astral.sh/uv/) | 0.12 or later | Installs Python and the dependencies |
| Python | 3.12 | `uv` fetches it if missing (`requires-python >= 3.12`) |
| bash, curl | macOS or Linux defaults | Used by `run.sh` |

Free ports on the host, bound to 127.0.0.1: **17474** (Neo4j HTTP / Browser) and **17687** (Bolt). The throwaway
test container uses **17688**. Image pulled on first run: `neo4j:2026.10.2-community-trixie`, pinned in
`docker-compose.yml`. No API keys, accounts or network access are needed after the image pull.

The default password `kgpoc-local-only` is for this local container only.

### Check the code (no Docker)

```bash
git clone https://github.com/santoshshinde2012/kg-neo4j-poc.git && cd kg-neo4j-poc
uv sync                 # create .venv and install dependencies, once
./run.sh check          # ruff, ruff format, mypy strict
./run.sh unit           # 151 unit tests with a coverage report, a few seconds
./run.sh offline-demo   # the full walkthrough on in-memory adapters
```

### Try it in one command (Docker running)

```bash
./run.sh up      # pulls neo4j:2026.10.2-community-trixie, waits for the health check, creates constraints
./run.sh demo    # reset, seed v1, seven questions, a bad release, a good release, rollback
```

Neo4j Browser is at <http://localhost:17474> (user `neo4j`, password `kgpoc-local-only`).

### Run the walkthrough by hand (Docker running)

Release ids continue from the last release stored in the demo volume. Run `./run.sh reset` first if you want the
R0001, R0002, R0003 numbering shown in this README.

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

`verify` resets the demo data, runs every stage (including `health`), keeps one log per stage in `results/verify/`, and exits non-zero if
any stage fails. It leaves Neo4j running with the demo data loaded. `./run.sh test` is the shorter loop (check, unit and
integration without touching the demo data).

Result of a clean-slate run on macOS (Apple silicon, Docker Desktop), 2026-11-29 (IST); the full table is saved in
`results/verify-summary.txt`:

```text
stage            result    time  detail
check            PASS        4s  mypy strict: 89 source files
unit             PASS       18s  151 passed, coverage 91%
reset+up         PASS       19s
seed             PASS        8s
demo             PASS        3s
health           PASS        2s  ready
offline-demo     PASS        0s
integration      PASS       65s  21 passed, coverage 96%
total            PASS      119s  Neo4j is still up with the demo data loaded
```

## Commands

| Command | What it does |
|---|---|
| `./run.sh up` | start Neo4j, wait for health, create constraints and indexes |
| `./run.sh seed [v1\|v2]` | build, validate and activate a dataset |
| `./run.sh demo` | the full walkthrough below |
| `./run.sh ask "<question>" [--region EU] [--accessory "Wire rack"] [--cook-time ...] [--release R0001] [--json]` | one question |
| `./run.sh release build <dataset> [--fault ...] [--switch]` | build and validate a candidate beside the live release |
| `./run.sh release list \| active \| history \| switch <id> \| rollback \| discard <id>` | manage releases |
| `./run.sh ingest-report [v1\|v2]` | dry run: what would be published, held or reported unsupported |
| `./run.sh offline-demo` | the demo on in-memory adapters |
| `./run.sh check` / `unit` / `integration` / `test` | quality gates (output in `results/`) |
| `./run.sh verify` | everything from a clean slate with a PASS/FAIL table and timings; resets the demo data |
| `./run.sh health [--json]` | readiness: server, database, schema, active release; exit 1 when not ready |
| `./run.sh status` / `logs` / `down` / `reset` | operations |
| `./run.sh backup [file]` | stop Neo4j, save the demo volume to a `.tar.gz` (default `backups/`), start Neo4j again ([operations guide](docs/operations.md)) |
| `./run.sh restore <file> --yes` | replace the demo volume with a backup; refuses to run without `--yes` |
| `./run.sh help` | every command with a one-line description, the exit status convention and where settings come from |

Supported question forms:

- `Which appliances can cook <food> in <mode> mode[, and at what temperature]?`
- `What does the <appliance> manual say about <topic>?`

Anything else returns `unsupported_question`. The complete output of a real run is in
[`results/sample-demo-output.txt`](results/sample-demo-output.txt). Excerpts follow; the `Unchecked:` line that ends
every answer is shown once.

### Walkthrough with real output

<p align="center">
  <img src="docs/images/ask-output.png" alt="Terminal snapshot of release list and a contextual temperature question" width="900">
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
release R0002  dataset=v2 (faults: stale-temperature:HO-600:200)  schema=manual-slice/1
  validation:
    [PASS] document-coverage     3 read, 1 unsupported and reported
    [PASS] review-queue          3 instruction(s) held, 1 file(s) unsupported, 1 warning(s)
    [PASS] graph-integrity       7 instructions, 14 entities, 3 documents, contract relationships only
    [FAIL] evidence-alignment    6/7 assertions supported; first failures: MAN-600@3 p.2 (Cooking guide, row 1): passage does not state the temperature '200'
    [PASS] retrieval-visibility  3/3 documents queryable
    [FAIL] golden-questions      5/7 passed
  NOT activated (blocking checks failed); active release is still R0001

release R0003  dataset=v2  schema=manual-slice/1
  documents        MAN-300@1 sha256:346056231b54, MAN-450@1 sha256:923461431692, MAN-600@3 sha256:b5f3ce933c2e
  validation: all 6 PASS
  activated: readers now use R0003 (previous: R0001)
  - Home Oven 600: 190 °C, Wire rack, cook time '25 to 30 minutes', region EU [F1: Preheat the oven for 10 minutes first.]  <MAN-600@3 p.2 (Cooking guide, row 1)>

==> 6/7 roll back to the last good release
active release: R0001 (was R0003)
  - Home Oven 600: 200 °C, Wire rack, cook time '25 to 30 minutes', region EU [F1: Preheat the oven for 10 minutes first.]  <MAN-600@2 p.2 (Cooking guide, row 1)>

==> 7/7 release list
release  status     created_at                 dataset
R0001    active     2026-11-29T07:13:21+00:00  v1
R0002    failed     2026-11-29T07:13:25+00:00  v2 (faults: stale-temperature:HO-600:200)
R0003    retired    2026-11-29T07:13:25+00:00  v2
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
| `NEO4J_PASSWORD` | `kgpoc-local-only` | local container password (read by `docker-compose.yml` for both containers). At least 8 characters; the default is refused for any Neo4j that is not on this machine |
| `NEO4J_CONNECT_TIMEOUT` / `NEO4J_CONNECT_RETRIES` / `NEO4J_RETRY_SECONDS` | `10` / `3` / `15` | seconds to open a connection, start-up attempts with backoff, seconds a transaction is retried after a transient error |
| `KG_LOG_LEVEL` / `KG_LOG_FORMAT` | `WARNING` / `text` | stderr logs: `DEBUG`, `INFO`, `WARNING`, `ERROR`; `text` or `json` (the CLI also takes `--log-level`) |
| `NEO4J_BOLT_PORT` / `NEO4J_HTTP_PORT` | `17687` / `17474` | host ports, bound to 127.0.0.1 |
| `NEO4J_TEST_URI` / `NEO4J_TEST_BOLT_PORT` / `NEO4J_TEST_HTTP_PORT` | `bolt://localhost:17688` / `17688` / `17475` | throwaway test database |
| `NEO4J_TEST_PASSWORD` | `NEO4J_PASSWORD` | only if the integration tests must use a different password than the container |
| `KG_PASSAGE_STORE` | `neo4j-fulltext` | `neo4j-fulltext`, `file-keyword`, `file-vector` (hashing embedder), `memory-keyword`, `memory-vector` (the two `memory-*` stores need `KG_BACKEND=memory`, because they vanish when the process ends) |
| `KG_BACKEND` | `neo4j` | `neo4j` or `memory` (the memory backend lives for one process, so use `./run.sh offline-demo` for it) |
| `KG_STATE_DIR` | `.state/` | where file passage stores write one JSON file per release |
| `KG_DATA_DIR` | `data/` | folder that holds `datasets/v1` and `datasets/v2` |

Every clone uses the compose project name `kg-neo4j-poc` by default, so two clones would share one container and one demo
volume. `run.sh` stops with a clear message instead of touching a project that another existing folder already owns;
set `COMPOSE_PROJECT_NAME` and different ports in `.env` to run clones separately.

The ports avoid 7474 and 7687 on purpose, so the POC does not collide with another local Neo4j. Copy `.env.example`
to `.env` to change them. `run.sh` and `docker compose` both read `.env`; a variable exported in your shell wins over the
file. Use plain `KEY=value` lines. A bad value (a port that is not a number, a short password, a quoted value, an unknown
backend) stops the command with one message that lists every problem and exits with status 2.

## Test suite

<p align="center">
  <img src="docs/images/test-summary.png" alt="Terminal snapshot of ruff, mypy, 151 unit tests and 21 integration tests" width="900">
</p>

| Layer | Count | Needs Docker | What it covers |
|---|---|---|---|
| Unit | 151 | no | readers, extraction, consolidation, validation rules, passages, resolver, pipeline on both datasets, support check, router, every answer status, release manager, fault injection, scorers, file store, CLI, the shared adapter contracts on in-memory and file adapters, every recipe under "Extending it", the layering rules (core code never imports an adapter or driver), `run.sh` behavior (usage first, compose project guard, settings validation, help, exit codes, the verify table, backup and restore) with stand-in `docker` and `uv`, the docs checks (every link, command, test name and setting named in the docs exists), and the production checks (configuration errors, driver retries and clean close, input limits, exit codes, logging, health, and a rule that no Cypher is built from strings) |
| Integration | 21 | yes (`neo4j-test`) | the same graph, passage and registry contracts on Neo4j; constraints and an online full-text index; hostile input; one-transaction writes; repeated writes and schema creation that change nothing; a half-built release that is marked failed and cleaned; health on a real server; wrong-password and unreachable-server handling; the integrity gate; reset after a schema change; Neo4j answers equal in-memory answers; the full release protocol; a Neo4j graph with a separate file passage store; the CLI demo with no driver warnings |

Coverage: `./run.sh unit` measures `src/kg_poc` with branch coverage and fails below 88% (`fail_under` in `pyproject.toml`);
the unit tests alone reach 91%, and `./run.sh integration` appends to the same data, so the combined figure it prints
(the Neo4j adapters included) is 96%.

Static checks: `uv lock --check` (the lock file matches `pyproject.toml`), `ruff check` (rule sets E, F, W, I, B, UP, SIM, RUF, N, ANN, PT, RET, C4, PL, S, T20, ARG),
`ruff format --check`, and `mypy --strict` over `src`, `tests` and `scripts`.

Integration tests run against a separate `neo4j-test` container on tmpfs, so `./run.sh test` never touches the demo
database. Latest local results on macOS (Apple silicon, Docker Desktop), 2026-11-29 (IST):

```text
$ uv lock --check       Resolved 22 packages
$ ruff check            All checks passed!
$ ruff format --check   89 files already formatted
$ mypy (strict)         Success: no issues found in 89 source files
unit                    151 passed in 5.29s, coverage 91%
integration             21 passed in 25.32s, coverage 96% with the unit data
total elapsed           80 s
```

Before opening a pull request, run `./run.sh verify`. Optional local hooks (lint, format and types on commit, unit
tests on push) are in [`.pre-commit-config.yaml`](.pre-commit-config.yaml); see [CONTRIBUTING.md](CONTRIBUTING.md).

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

## Design (SOLID)

| Principle | Where it shows |
|---|---|
| **Single responsibility** | One job per class: `MarkdownTableExtractor` parses, `FragmentConsolidator` merges, `RowInterpreter` maps cells to drafts, `ContractValidator` decides publish or hold, `PassageSupportChecker` checks one claim against one passage, `EvidenceJoiner` retrieves and checks, `QuestionAnswerer` orchestrates, `TemplateAnswerComposer` renders, and each release gate is its own class. |
| **Open/closed** | New readers register in `ReaderRegistry`; new validation rules are passed to `ContractValidator(rules=...)`; new passage stores are one entry in `PASSAGE_STORES`; new release gates are one `CheckFactory`; new faults implement `BuildFault`. Tests add a CSV reader and an extra validation rule without touching core code. |
| **Liskov substitution** | `tests/contracts/` defines the behavior every graph store, passage store and registry must share. The same suites pass on in-memory, file and Neo4j implementations, and an integration test asserts Neo4j answers equal in-memory answers for every golden question. |
| **Interface segregation** | Narrow ports: `EntityLookup`, `GuidanceQuery`, `GraphInspector` and `GraphWriter` are separate even though one Neo4j class implements all four. The answerer sees only `ReleaseReader` (two read methods), not the whole registry. |
| **Dependency inversion** | Core modules (`domain`, `ingest`, `answering`, `release`) import only `ports.py` and the domain. `composition.py` is the composition root; constructors are keyword-only and receive their collaborators. `domain/` imports nothing from infrastructure. |

Model and embedding steps sit behind ports with deterministic local defaults: `TableExtractor` (a rule-based parser in
place of a schema-guided model task), `Embedder` (`HashingEmbedder`), `PassageScorer`, `QuestionRouter` and
`AnswerComposer`. A hosted model can implement any of them; the evidence checks stay the same.

### Extending it

Each recipe below is exercised by `tests/unit/test_extension_points.py`, which swaps one piece and runs the real release
flow. `tests/unit/test_architecture.py` keeps the layering honest: core packages never import an adapter, the Neo4j
driver or the composition root.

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
- **A new domain:** the domain words live in `domain/` and `ontology.py`; the release, evidence and answering
  machinery does not depend on cooking.

## Project layout

```text
kg-neo4j-poc/
  run.sh                     entry point for every command
  docker-compose.yml         neo4j (demo volume) and neo4j-test (tmpfs, profile "test"); image pinned by digest, limits, healthcheck
  pyproject.toml, uv.lock    Python 3.12, uv, ruff, mypy strict, pytest
  .github/FUNDING.yml        the Sponsor button
  .pre-commit-config.yaml    optional local hooks
  backups/                   volume backups from ./run.sh backup (ignored by git)
  data/datasets/
    v1/  catalog.csv, vocabulary.json, golden.json, manuals/ (2 Markdown, 1 PDF, 1 PNG)
    v2/  same, with manual MAN-600 version 3 (one temperature changes)
  src/kg_poc/
    domain/                  pure model: entities, evidence, UseInstruction, ontology contract, answers, releases
    ports.py                 every interface the core depends on
    ingest/                  catalog, acquire, readers/, extract/, interpret, validate, passages, pipeline
    adapters/                Neo4j graph, passages, registry, health probe and connection; in-memory ones; clocks
    retrieval/               keyword and embedding scorers, in-memory and file passage stores
    answering/               router, support check, evidence joiner, answer service, composer
    release/                 gates, fault injectors, release manager
    composition.py           composition root
    config.py                validated settings (one error lists every problem)
    logging_config.py        stderr logging, text or JSON
    cli.py, presenters.py, demo.py
  tests/
    contracts/               shared adapter contracts (graph, passages, registry)
    unit/                    151 tests, no Docker (includes test_extension_points.py, test_architecture.py, test_run_script.py, test_production_readiness.py and test_docs.py)
    integration/             21 tests against neo4j-test (includes test_production.py)
  scripts/
    make_sample_files.py     regenerates the sample PDF and PNG (reproducible hash)
    render_snapshots.py      README terminal and findings images from saved results
    render_diagrams.py       architecture, graph-model and use-case SVG/PNG
    render_release_graph.py  R0001 subgraph from a live Neo4j query (SVG plus PNG)
    capture_neo4j_browser.py Neo4j Browser screenshot (Playwright + installed Chrome)
    capture_readme_evidence.sh  recapture walkthrough output and redraw images
  docs/
    use-case.md              the use case in full: problem, data, demo questions, release story, real-domain mapping
    design-notes.md          why this example, scope decisions, coverage, technical findings
    operations.md            configuration, logging, health, backup and restore, upgrades, security notes
    images/                  README snapshots committed in this repository
  results/
    sample-demo-output.txt   full `./run.sh demo` output from the captured run
    summary.json             parsed numbers used by the findings images
    r0001-convection-graph.json  live query used to redraw the release graph
    walkthrough/             per-command excerpts used by the snapshots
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
| integration tests fail to connect | `./run.sh integration` starts `neo4j-test` itself; check port 17688 is free |

## Production readiness

This is a local proof of concept. It is built so that the parts that cost the most to retrofit (configuration, failure
handling, idempotent writes, reproducible builds) are already right, and so that the gaps are listed instead of
hidden. The details of each "does" cell are in the [operations guide](docs/operations.md).

| Area | What the POC does | What a real deployment still needs |
|---|---|---|
| Configuration and secrets | Settings are validated at start and every problem is listed at once; ports, project name and password length are checked before Docker starts; the development password is refused for any non-local Neo4j; `.env` is git-ignored; secrets are never logged | A secret manager or orchestrator secrets, rotation, and a separate configuration per environment |
| Authentication and permissions | One Neo4j user (Community edition has no roles); containers bind to 127.0.0.1; `no-new-privileges` | Per-service identities, a read-only role for answering and a publisher role for releases (Enterprise or Aura), SSO, and per-manual access control applied before retrieval |
| Transport security | Plain Bolt on the loopback interface; a warning for a non-local URI without TLS | `bolt+s://` or `neo4j+s://` with certificates for every hop, and network policy around the database |
| Logging and tracing | Leveled logs on stderr, text or JSON, with release lifecycle events; one-line errors with a stable exit status | Central log shipping, correlation ids per request, retention policy, and audit logging of who published or rolled back |
| Monitoring and alerting | `./run.sh health` (server, database, schema, active release) and a Docker healthcheck | Metrics (latency, error rate, release age), dashboards, alerting and on-call, and a synthetic question that runs on a schedule |
| Connection handling | Timeouts, a connection lifetime, start-up retries with backoff, managed transactions that retry transient errors, drivers closed on every path | Pool sizing from load tests, circuit breaking, and a request deadline |
| Data integrity | Unique constraints, idempotent `MERGE` writes, a failed build is marked failed and cleaned, six release gates, a pointer switch in one transaction, rollback | Concurrent-publisher locking (release ids come from a count today), and a reconciliation job that finds orphaned artifacts |
| Injection and input | Parameterized Cypher only (a test enforces it), full-text input reduced to plain terms, length and format limits on every CLI argument | The same limits at an API boundary, rate limiting, and a review of any query added later |
| Reproducibility | `uv.lock` enforced (`--locked` and `uv lock --check`), image pinned by digest, Python 3.12 pinned in `pyproject.toml` | Image scanning, a software bill of materials, and a scheduled dependency and image update process |
| Backup and recovery | `./run.sh backup` and `restore` of the data volume, rebuild from `data/` with `seed`, documented upgrade and rollback | Off-machine and off-site backups, tested restore drills, Enterprise online backup, and recovery time and point objectives |
| Availability | One container with `restart: unless-stopped` and a 60 s clean stop | A cluster (Enterprise or Aura) across zones, rolling upgrades, and a stateless service tier behind a load balancer |
| Scaling and capacity | Resource limits (1.5 GB, 2 CPUs); a 4-manual dataset | Load tests, sizing, per-release index isolation instead of a top-10,000 post-filter, batch ingestion workers, and cost controls for large manuals |
| Delivery pipeline | No hosted automation by design: `./run.sh verify` runs every gate locally and prints a PASS/FAIL table; coverage floor of 88% | The same stages (`check`, `unit`, `integration`, `verify`) run by the team's own pipeline elsewhere, signed images, and protected branches |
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
- **Not modeled yet:** permissions before retrieval, time validity of a manual version, withdrawal and correction
  propagation, answer caches, the separate documents a manual can refer to, and a reviewed merge workflow for entity
  resolution.
- **A CLI, not a service.** Each request resolves the active pointer once and passes that release id to every read,
  which is the property the design needs. There is no API server, load testing or pool tuning, and two people
  publishing at the same moment are not coordinated beyond the unique constraint on the release id.

## Cleanup

```bash
./run.sh down     # stop containers, keep the demo volume
./run.sh reset    # stop containers, delete the demo volume and .state/ (`./run.sh verify` also does this first)
rm -rf backups    # optional: saved volume backups, if you made any
docker image rm neo4j:2026.10.2-community-trixie   # optional, frees about 670 MB
```

## Related reading

This project accompanies a knowledge graph article series: "Graph Plus Documents", "From PDF Pages to Graph Facts"
and "A Document Intelligence Strategy". The design notes describe which ideas from the series are covered here.

## Cite or reference

If you use or refer to this project, please cite it using [CITATION.cff](CITATION.cff).

## License and support

Released under the [MIT license](LICENSE). Copyright (c) 2026 Santosh Shinde.

If this project helped you, you can support more work like it:

- [Sponsor on GitHub](https://github.com/sponsors/santoshshinde2012)
- [Buy Me a Coffee](https://buymeacoffee.com/santoshshin)
