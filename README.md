<div align="center">

<img src="docs/images/logo.svg" alt="Graph Plus Documents logo" width="88" height="88">

<h1>Graph Plus Documents</h1>

<p><strong>Cited answers from a Neo4j graph and manual passages, released like software.</strong><br>
A local proof of concept: runs on a laptop, needs no API keys.</p>

<p>
<a href="https://www.python.org/"><img alt="Python 3.12" src="https://img.shields.io/badge/python-3.12-3776AB?style=flat-square&logo=python&logoColor=white"></a>
<a href="https://neo4j.com/"><img alt="Neo4j 2026.10 Community" src="https://img.shields.io/badge/neo4j-2026.10_community-018BFF?style=flat-square&logo=neo4j&logoColor=white"></a>
<a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-blue?style=flat-square"></a>
</p>

<p>
<img alt="Tests: 1055 unit and 28 integration passing" src="https://img.shields.io/badge/tests-1055_unit_%2B_28_integration-2EA44F?style=flat-square">
<img alt="Coverage: 94 percent" src="https://img.shields.io/badge/coverage-94%25-2EA44F?style=flat-square">
<a href="https://docs.astral.sh/ruff/"><img alt="Code style: ruff" src="https://img.shields.io/badge/code_style-ruff-261230?style=flat-square&logo=ruff&logoColor=D7FF64"></a>
<img alt="Types: mypy strict" src="https://img.shields.io/badge/types-mypy_strict-2A6DB2?style=flat-square">
</p>

<p>
<a href="#the-use-case">Use case</a> ·
<a href="#quick-start">Quick start</a> ·
<a href="#architecture">Architecture</a> ·
<a href="#results-at-a-glance">Results</a> ·
<a href="docs/use-case.md">Use case in full</a> ·
<a href="docs/walkthrough.md">Walkthrough</a> ·
<a href="docs/document-walkthrough.md">Document walkthrough</a> ·
<a href="docs/README.md">Docs index</a> ·
<a href="docs/cli.md">CLI reference</a> ·
<a href="docs/design-notes.md">Design notes</a> ·
<a href="docs/running.md">Operations</a> ·
<a href="CONTRIBUTING.md">Contributing</a>
</p>

</div>

> [!NOTE]
> **Made-up data only.** Every appliance, model number, manual and setting here is invented ("Home Oven 600",
> "Compact Oven 450", "Air Fryer 300"). No real brand or product is used, and nothing here is cooking advice.

## The approach in one picture

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/approach-dark.svg">
    <img src="docs/images/approach-light.svg" alt="The approach in one picture: files go through a front door and readers, typed blocks, clean chunks, one Neo4j database for the knowledge base and the graph, retrieval and the answer ladder, with security, quality and operations across every step." width="900">
  </picture>
</p>

Files of many types become typed blocks, then clean chunks. One Neo4j database holds both the knowledge base (what a
document says) and the graph (how things connect). A router picks the path, and every answer ends on one rung of the
ladder: ANSWER, ANSWER WITH A WARNING, PARTIAL ANSWER or COULD NOT ANSWER. [The documents
walkthrough](docs/document-walkthrough.md) shows all four with real output.

<details>
<summary><b>Contents</b></summary>

1. [The use case](#the-use-case)
2. [Why this exists](#why-this-exists)
3. [Architecture](#architecture)
4. [What it proves](#what-it-proves)
5. [Results at a glance](#results-at-a-glance)
6. [Quick start](#quick-start)
7. [Commands](#commands)
8. [Configuration](#configuration)
9. [Test suite](#test-suite)
10. [Design](#design)
11. [Project layout](#project-layout)
12. [Troubleshooting](#troubleshooting)
13. [Production readiness](#production-readiness)
14. [Limits](#limits)
15. [Cleanup](#cleanup)
16. [Related reading](#related-reading)
17. [Cite or reference](#cite-or-reference)
18. [License, credits and support](#license-credits-and-support)

More documents: [the walkthrough](docs/walkthrough.md), [the use case in full](docs/use-case.md),
[design notes](docs/design-notes.md), [operations guide](docs/running.md), [contributing](CONTRIBUTING.md),
[security policy](SECURITY.md). The full list, by what you want to do, is under
[Where to read next](#where-to-read-next).

</details>

## The use case

**The problem.** Many products have many manuals, and one question rarely has one answer. "At what temperature can I
cook chicken wings in convection mode?" depends on the model, the region the manual was written for, the accessory
in use, the mode, and the footnote on that table row. Manuals are also revised, so yesterday's correct number can
become today's wrong one. A system that answers confidently without proof, guesses missing context, or serves a stale
number is worse than no system.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/use-case-dark.svg">
    <img src="docs/images/use-case-light.svg" alt="A question goes to graph facts, manual text, an evidence check and a cited answer, with side exits for an ambiguous name, missing context and nothing found. A new manual becomes a candidate, passes six gates, goes live and can be rolled back." width="900">
  </picture>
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

> [!TIP]
> **Want the full guide?** [docs/walkthrough.md](docs/walkthrough.md) is the one page to read first. It follows one
> appliance, one short manual and one new version through every step (extract, build, six gates, graph, questions, a
> refusal, a bad release, a good one and a rollback). It shows real Neo4j Browser screenshots of the graph, schema,
> search and release switch, the real Cypher behind one answer, and ends with the advantages, the limits and when to use
> it. The sample set is in [`examples/walkthrough/`](examples/walkthrough/).

**Where an answer comes from.** The walkthrough works from one made-up manual of 24 lines. The answer to "at what
temperature can I toast a bagel, in the EU, on the wire rack?" rests on line 17 of that file and its footnote on line 21.
The picture marks them, and also the second fact that the question leaves out and the row that was held for review.
[The walkthrough](docs/walkthrough.md#74-follow-one-document-end-to-end) follows that one document from the file, through
its passages, the graph, the six gates and the evidence check, to the cited answer, with every identifier taken from the
real run.

<p align="center">
  <img src="docs/images/walkthrough/doc-manual-evidence.svg" alt="The sample manual with line numbers. Line 17 of the cooking guide table and its footnote on line 21 are highlighted as the evidence for the answer. Lines 12 and 15 give them meaning. Line 18 is a second fact that is not used, and line 19 is held for review." width="820">
</p>

## Why this exists

"Which appliances can cook chicken wings in convection mode, and at what temperature?" sounds like one question. It
is two.

- **Which** is a relationship question: which appliances, foods, modes and manual versions are connected. Vector
  search can return a passage that *sounds* relevant without establishing that this appliance lists this food in this
  mode, or that the passage comes from the current manual version.
- **What does it say** is a document question: the temperature, its unit, the cook time, the accessory and the
  footnote that qualifies it. Flattening that into graph properties loses the conditions. Flattening it into separate
  appliance-to-food and appliance-to-mode edges can combine rows that never belonged together.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/graph-plus-documents-dark.svg">
    <img src="docs/images/graph-plus-documents-light.svg" alt="Which things are connected is answered by the graph. What does it say is answered by manual passages. A support check compares both before one cited answer is given." width="900">
  </picture>
</p>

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

Catalog and manuals are read into one candidate release. Valid rows become use-instruction nodes in the graph, and
passages go to a separate store. Six gates decide whether the candidate can become the active release. A question is
then answered only against that pinned release.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/architecture-dark.svg">
    <img src="docs/images/architecture-light.svg" alt="run.sh and the CLI call the core: ingest, release manager, six gates and the ask service. The core depends only on ports. Adapters implement the ports: Neo4j graph, passages and registry in Docker, files on disk, and in-memory stores." width="900">
  </picture>
</p>

Each card is a small class behind a port in `src/kg_poc/ports.py`. `src/kg_poc/composition.py` is the only module that
names concrete classes, so a store is swapped by changing one line there.

### The seven stages

The document-intelligence layer follows the target architecture: business sources, intake, content extraction,
understanding, graph building, knowledge stores, and use and operate. The stage checklist in
[docs/article-coverage.md](docs/article-coverage.md) lists every box below with its code, command and test, and the [step-by-step guides](docs/flow/README.md) walk one sample (a mixed PDF and a contract) through all seven stages with the real input and output of every box.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/stage-map-dark.svg">
    <img src="docs/images/stage-map-light.svg" alt="The seven stages of the architecture, left to right: business sources, intake, content extraction, understanding, graph building, knowledge stores, and use and operate, with every box in each stage." width="900">
  </picture>
</p>

### Asking a question

Every request pins one release and passes its id to every read. The answer carries one of eight statuses, and each
status has a reason:

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/answer-statuses-dark.svg">
    <img src="docs/images/answer-statuses-light.svg" alt="The eight answer statuses. Answered is the only one that states a finding. Needs context, ambiguous name and unknown name ask for more. No extracted assertion, withheld and evidence unavailable say there is nothing to prove an answer. Unsupported question is out of scope." width="900">
  </picture>
</p>

| Status | Meaning |
|---|---|
| `answered` | graph facts found and every one is supported by its passage; each line has a citation |
| `needs_context` | the facts depend on a region or accessory the question did not give; no temperature is stated |
| `ambiguous_name` | a name matches more than one food or mode, so nothing is guessed |
| `unknown_name` | a name matches nothing in the vocabulary |
| `no_extracted_assertion` | the graph has no such fact; passages that mention it are shown as leads, not as an answer |
| `withheld` | a fact was found but its passage does not support it, so it is not shown |
| `evidence_unavailable` | the pinned release is not readable in every store, or no release is active yet |
| `unsupported_question` | the question is not one of the two supported forms |

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/question-flow-dark.svg">
    <img src="docs/images/question-flow-light.svg" alt="How one question is answered. Neo4j pins the active release, matches names, looks up the graph and searches the passage text. The application reads the question, checks that the passage supports the graph fact, and writes a cited answer. A question can stop early with a status: evidence unavailable, unsupported question, unknown or ambiguous name, no extracted assertion, withheld, or needs context." width="900">
  </picture>
</p>

### Graph model

The use instruction is the intermediary node, so a temperature can never be combined with a food from another row.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/graph-model-dark.svg">
    <img src="docs/images/graph-model-light.svg" alt="Graph model. A use instruction points to its food, its mode, its appliance and the manual that states it. An appliance points to its manual and to its features." width="900">
  </picture>
</p>

A use instruction points to its food, its mode, its appliance and the manual that states it (`FOR_FOOD`, `IN_MODE`,
`FOR_APPLIANCE`, `STATED_IN`). An appliance points to its manual and its features (`HAS_MANUAL`, `HAS_FEATURE`).

- Every node carries `release_id`. Composite uniqueness constraints such as `(release_id, id)` and
  `(release_id, assertion_id)` keep re-runs idempotent and let a candidate sit beside the live release.
- The permitted relationships, their direction, required fields, allowed units and plausible temperature bounds live
  in one module, `src/kg_poc/domain/ontology.py`. The graph integrity gate fails a release that uses any other
  relationship type.
- `Alias` nodes (not drawn above) are a lookup aid for name resolution, not domain meaning: an alias points at an
  Appliance, Food, Mode or Feature with a `NAMES` relationship. A shared alias points at two entities, so ambiguity is
  a query result instead of a silent choice.

The same graph in release R0001, drawn from a live Bolt query of the running database: every use instruction here is
for Chicken wings in Convection mode. A captured query result is saved at `results/r0001-convection-graph.json`, so
the figure can be redrawn offline with `--from-json`.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/release-graph-dark.svg">
    <img src="docs/images/release-graph-light.svg" alt="In release R0001, three use instructions for Chicken wings in Convection mode. Two point to Compact Oven 450 and its manual MAN-450@1, one to Home Oven 600 and its manual MAN-600@2. The appliances point to their features." width="860">
  </picture>
</p>

A real Neo4j Browser view of the same release, captured from the running database after the walkthrough below:

<p align="center">
  <img src="docs/images/neo4j-browser.png" alt="Neo4j Browser showing the Cypher query and a graph of 9 nodes and 12 relationships for Chicken wings in Convection mode in release R0001" width="860">
</p>

Redraw the figures with `uv run python scripts/render_diagrams.py` and
`uv run python scripts/render_release_graph.py` (add `--sample` for the walkthrough graph). Recapture the Browser screenshot against a running
demo database with `uv run --with playwright python scripts/capture_neo4j_browser.py` (uses the installed Chrome at
<http://127.0.0.1:17474/browser/>).

### Release protocol

A release is built beside the live one, checked by six gates, and switched in with one pointer change.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/release-lifecycle-dark.svg">
    <img src="docs/images/release-lifecycle-light.svg" alt="The life of a release. A build starts as a candidate. If the gates pass it is validated, a switch makes it active, and a later release makes it retired. A rollback makes a retired release active again. A candidate whose gate fails is marked failed. Failed and retired releases can be discarded." width="776">
  </picture>
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/gates-dark.svg">
    <img src="docs/images/gates-light.svg" alt="Six release gates run in order: document coverage, review queue (reports only), graph integrity, evidence alignment, retrieval visibility and golden questions. If every blocking gate passes the release goes live, otherwise it is kept out." width="900">
  </picture>
</p>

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

The whole release story in one picture: the first release goes live, a bad build is kept out by two gates, a fixed build goes live, and a rollback restores the first one.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/release-story-dark.svg">
    <img src="docs/images/release-story-light.svg" alt="Release story in four steps. The first release passes all six gates and goes live. A bad build fails the evidence alignment and golden questions gates and is kept out. A fixed build passes and goes live with the new value. A rollback makes the first release live again." width="900">
  </picture>
</p>

**Headline numbers**

- R0001 (v1): all 6 gates PASS, activated; Home Oven 600 convection is 200 °C
- R0002 (v2, `stale-temperature:HO-600:200`): evidence-alignment FAIL 6/7, golden-questions FAIL 5/7, not activated
- R0003 (v2): all 6 gates PASS, activated; Home Oven 600 convection is 190 °C
- Rollback restored R0001 (was R0003) and the 200 °C answer
- Ingest of v1: 3 manuals read, 1 unsupported PNG, 3 rows held, 1 catalog/manual name warning
- Tests: 1055 unit in 21 s and 28 integration in 34 s, 146 s for the whole `./run.sh verify`; coverage 94% (unit) and 97% (with integration); ruff and mypy strict clean on 303 files

### Release gates

| Gate | R0001 (v1) | R0002 (stale fault) | R0003 (v2) |
|---|:---:|:---:|:---:|
| `document-coverage` | pass | pass | pass |
| `review-queue` | pass | pass | pass |
| `graph-integrity` | pass | pass | pass |
| `evidence-alignment` | pass | **FAIL** | pass |
| `retrieval-visibility` | pass | pass | pass |
| `golden-questions` | pass | **FAIL** | pass |

### Seven questions against R0001

| Question | Status |
|---|---|
| Which, no rate | `answered` |
| Rate, no context | `needs_context` |
| Rate, region and accessory | `answered` |
| What the manual says | `answered` |
| Cross-page PDF row | `answered` |
| Empty graph result | `no_extracted_assertion` |
| Ambiguous name | `ambiguous_name` |

### Dataset v1

| What dataset v1 produced | Count |
|---|---:|
| Use instructions published | 7 |
| Passages indexed | 22 |
| Rows held for review | 3 |
| Unsupported files reported | 1 |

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
| Quality gates | `ruff check` all passed; `ruff format --check` 395 files already formatted; `mypy --strict` no issues in 307 source files; 1055 unit passed in 21 s; 28 integration passed in 34 s; coverage 94% (unit) and 97% (unit plus integration); total elapsed 146 s |

</details>

The terminal images are drawn by `scripts/render_snapshots.py` from `results/sample-demo-output.txt` and
`results/walkthrough/`, and a test keeps the tables above identical to `results/findings.md`. Regenerate them after a new run with
`uv run python scripts/render_snapshots.py`. To recapture command output first, run
`scripts/capture_readme_evidence.sh` against a seeded demo database.

## Quick start

### Prerequisites

| Tool | Version tested | Notes |
| --- | --- | --- |
| Docker Desktop (or Docker Engine with Compose) | 4.93.0 (Engine 29.8.1, Compose v5.5.1) on macOS Apple silicon | About 1 GB of free memory for the Neo4j container |
| [uv](https://docs.astral.sh/uv/) | 0.12 or later | Installs Python and the dependencies |
| Python | 3.12 | `uv` fetches it if missing (`requires-python >= 3.12`) |
| bash | macOS or Linux default | Runs `run.sh` |

Free ports on the host, bound to 127.0.0.1: **17474** (Neo4j HTTP / Browser) and **17687** (Bolt). The throwaway
test container uses **17688**. Image pulled on first run: `neo4j:2026.10.2-community-trixie`, pinned in
`docker-compose.yml`. No API keys, accounts or network access are needed after the image pull.
To use other ports, copy `.env.example` to `.env` and change them. Rough timings on an Apple-silicon laptop with the
image already pulled: `check` 5 s, `unit` 25 to 45 s, `up` 30 s, `demo` 40 s and `verify` 2 to 5 minutes. The first
`up` also downloads the image.

> [!WARNING]
> The default password `kgpoc-local-only` is for this local container only. The settings check refuses it for any
> Neo4j address that is not local.

### Check the code (no Docker)

```bash
git clone https://github.com/santoshshinde2012/kg-neo4j-poc.git && cd kg-neo4j-poc
uv sync                 # create .venv and install dependencies, once
./run.sh check          # ruff, ruff format, mypy strict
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
> [Graph model](#graph-model) to see the release-scoped graph.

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

The answer starts with a rung label and lists its sources. [The documents walkthrough](docs/document-walkthrough.md)
runs this flow step by step, with a diagram, the input and the real output for each step, and shows the other three
rungs.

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

> [!TIP]
> `./run.sh verify` is the one command to trust: it proves the whole POC from a clean slate.

`verify` resets the demo data, runs every stage (including `health`), keeps one log per stage in `results/verify/`, and exits non-zero if
any stage fails. It leaves Neo4j running with the demo data loaded. `./run.sh test` is the shorter loop (check, unit and
integration without touching the demo data).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/verify-pipeline-dark.svg">
    <img src="docs/images/verify-pipeline-light.svg" alt="run.sh verify runs eight stages from a clean slate: check, unit, reset and up, seed, demo, health, offline demo and integration." width="900">
  </picture>
</p>

Result of a clean-slate run on macOS (Apple silicon, Docker Desktop), 2026-11-30 (IST); the full table is saved in
`results/verify-summary.txt`:

```text
stage            result    time  detail
check            PASS        1s  mypy strict: 307 source files
unit             PASS       42s  1055 passed, coverage 94%
reset+up         PASS       23s  
seed             PASS        7s  
demo             PASS        4s  
health           PASS        1s  ready
offline-demo     PASS        0s  
integration      PASS       68s  28 passed, coverage 97%
total            PASS      146s  Neo4j is still up with the demo data loaded
```

### Where to read next

| I want to | Read |
|---|---|
| see the document flow with real output, including a warning, a partial answer and a decline | [docs/document-walkthrough.md](docs/document-walkthrough.md) |
| follow one sample through all seven stages, box by box | [docs/flow/README.md](docs/flow/README.md) |
| follow the appliance example with a bad release and a rollback | [docs/walkthrough.md](docs/walkthrough.md) |
| find any page of the docs | [docs/README.md](docs/README.md) |
| look up a command and its options | [docs/cli.md](docs/cli.md) |
| look up a setting, its default and its accepted values | [docs/configuration.md](docs/configuration.md) |
| fix an error message or a held file | [docs/troubleshooting.md](docs/troubleshooting.md) |
| see what is production-grade, what a deployment would swap and the checklist | [docs/production-readiness.md](docs/production-readiness.md) |
| map an article term to the name the code uses | [docs/glossary.md](docs/glossary.md) |
| see which package implements which stage | [docs/architecture.md](docs/architecture.md) |
| run it, back it up, monitor it | [docs/operations.md](docs/operations.md) and [docs/running.md](docs/running.md) |
| take it to real documents: phases, gates, the 17 open decisions | [docs/rollout.md](docs/rollout.md) |
| size the hosting and the cost | [docs/infrastructure.md](docs/infrastructure.md) |
| understand scanning, personal data and the red-team test | [docs/protection.md](docs/protection.md) |
| see where every point of the two articles lives in code, command and test | [docs/article-coverage.md](docs/article-coverage.md) |
| see what changed in each release | [CHANGELOG.md](CHANGELOG.md) |

## Commands

Every command with its options and an example is in the [CLI reference](docs/cli.md). The tables below are the short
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
| `./run.sh check` / `unit` / `integration` / `test` | quality gates (output in `results/`) |
| `./run.sh verify` | everything from a clean slate with a PASS/FAIL table and timings; resets the demo data |
| `./run.sh health [--json]` | readiness: server, database, schema, active release; exit 1 when not ready |
| `./run.sh docs ingest [<folder>]`, `docs show [--as-of DATE] [--doc ID]`, `docs check` | the article-shaped corpus (contracts, vendors, policies): sections, chunks with a where-am-I line, tables, versions with valid dates, and its integrity rules. `docs ingest data/docint/types` reads one file of every type (PDF with text, a table, a chart picture and a scanned page, Word, PowerPoint, Excel, HTML, CSV and more); see [docs/document-types.md](docs/document-types.md) for what each type gives and where it stops, and [docs/article-coverage.md](docs/article-coverage.md) |
| `./run.sh docs graph build`, `graph show [--name NAME]`, `graph review`, `graph decide PAIR same\|different`, `graph undo SAMEAS`, `graph eval`, `graph check`, `graph prune`, `graph communities [--refresh] [--full]` | the entity graph over the stored corpus: a checked extraction, mentions, layered entity resolution with a review queue and undo, `REFERS_TO` links between sections, evidence on every fact, and community reports for whole-collection questions; see [docs/entity-graph.md](docs/entity-graph.md) and [docs/communities.md](docs/communities.md) |
| `./run.sh docs index`, `docs search QUERY [--mode keyword\|vector\|hybrid\|rerank] [--as-of DATE]`, `docs search-eval` | embed the chunks into the vector index, search them by keyword, vector, rank fusion or re-rank, and measure what the where-am-I line adds; see [docs/search.md](docs/search.md) |
| `./run.sh docs ask QUESTION [--as-of DATE] [--json]`, `docs ask-eval` | route a question to one of five paths, gather evidence, write cited claims, check them and say how far the system may commit (answer, warning, partial, decline); see [docs/answers.md](docs/answers.md) |
| `./run.sh docs redact TEXT` | show what personal-data masking does to a text; ingest masks personal data before any index, captures the source's access rules as metadata and scans files for malware; see [docs/protection.md](docs/protection.md) |
| `./run.sh docs reingest [<folder>] [--dry-run] [--prune]` | compare the folder with what is stored (by file hash, archives by their members), re-read only what changed, then rebuild the entity graph, communities and search index and write an audit event; `--prune` also removes documents whose file is gone; see [docs/running.md](docs/running.md) |
| `./run.sh docs audit`, `gaps`, `gap-close`, `report`, `feedback`, `metrics`, `quality`, `canary`, `compare`, `delete` | the audit trail, the gap log with a weekly review, one-tap reports, metrics, answer quality, canary questions, compare with the last good run, and a delete that removes what only that file supported; see [docs/running.md](docs/running.md) |
| `./run.sh status` / `logs` / `down` / `reset` | operations |
| `./run.sh backup [file]` | stop Neo4j, save the demo volume to a `.tar.gz` (default `backups/`), start Neo4j again ([operations guide](docs/running.md)) |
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
  <img src="docs/images/ask-output.svg" alt="Terminal: release list, then a temperature question with region and accessory answered with two cited findings" width="900">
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
| `NEO4J_PASSWORD` | `kgpoc-local-only` | local container password (read by `docker-compose.yml` for both containers). At least 8 characters; the default is refused for any Neo4j that is not on this machine |
| `NEO4J_CONNECT_TIMEOUT` / `NEO4J_CONNECT_RETRIES` / `NEO4J_RETRY_SECONDS` | `10` / `3` / `15` | seconds to open a connection, start-up attempts with backoff, seconds a transaction is retried after a transient error |
| `KG_LOG_LEVEL` / `KG_LOG_FORMAT` | `WARNING` / `text` | stderr logs: `DEBUG`, `INFO`, `WARNING`, `ERROR`; `text` or `json` (the CLI also takes `--log-level`) |
| `KG_READ_GUARD` | `process` | how document readers run: `process` (a child process with a time and CPU limit, so one bad file fails alone) or `direct` |
| `KG_OCR` | `auto` | text from scans and pictures: `auto` picks Apple Vision on a Mac, else Tesseract, else none; or name `tesseract`, `apple-vision` (macOS) or `none` |
| `KG_OLLAMA_TIMEOUT` / `KG_OLLAMA_RETRIES` | `180` / `2` | seconds one model call may take, and the tries after the first for a failure that may pass (no connection, timeout, 429, 5xx) |
| `KG_VISION_MODEL` / `KG_OLLAMA_URL` | empty / `http://localhost:11434` | an Ollama vision model that reads charts in pictures; empty means off |
| `KG_EMBED_MODEL` | empty | an Ollama embedding model for chunk search; empty means the hashing embedder |
| `KG_EXTRACT_MODEL` | empty | an Ollama model that extracts entities and relations; empty means the rule extractor |
| `KG_ANSWER_MODEL` | empty | an Ollama model that writes answers from the evidence (every claim is still checked); empty means the extractive writer |
| `KG_MALWARE_SCANNER` | `auto` | the scan at the front door: `auto` uses ClamAV when `clamscan` is installed, `clamav` requires it (an unscannable file is held), `signature` keeps only the local signature check, `stub` scans nothing (tests) |
| `KG_PII` | `on` | `on` masks personal data (names of mailboxes, phones, card numbers, IBANs, national ids) before any index sees the text; `off` keeps the text as read |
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

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/config-precedence-dark.svg">
    <img src="docs/images/config-precedence-light.svg" alt="A setting is read from the shell first, then the .env file, then the built-in default. The result is checked as a whole. If every value is valid the command runs, otherwise it exits with status 2 and lists every problem." width="856">
  </picture>
</p>

## Test suite

<p align="center">
  <img src="docs/images/test-summary.svg" alt="Terminal: ruff, mypy strict, 1055 unit tests and 28 integration tests passing" width="760">
</p>

| Layer | Count | Needs Docker | What it covers |
|---|---|---|---|
| Unit | 1055 | no | readers, extraction, consolidation, validation rules, passages, resolver, pipeline on both datasets, support check, router, every answer status, release manager, fault injection, scorers, file store, CLI, the shared adapter contracts on in-memory and file adapters, every recipe under "Extending it", the layering rules (core code never imports an adapter or driver), `run.sh` behavior (usage first, compose project guard, settings validation, help, exit codes, the verify table, backup and restore) with stand-in `docker` and `uv`, the docs checks (every link, command, test name and setting named in the docs exists, any Mermaid block has a known type, every figure comes in light and dark with a PNG, one icon means one concept, the committed SVGs equal what the code draws and the walkthrough graph equals the saved Cypher results, the badges match the saved results), and the production checks (configuration errors, driver retries and clean close, input limits, exit codes, logging, health, and a rule that no Cypher is built from strings) |
| Integration | 28 | yes (`neo4j-test`) | the same graph, passage and registry contracts on Neo4j; constraints and an online full-text index; hostile input; one-transaction writes; repeated writes and schema creation that change nothing; a half-built release that is marked failed and cleaned; health on a real server; wrong-password and unreachable-server handling; the integrity gate; reset after a schema change; Neo4j answers equal in-memory answers; the full release protocol; a Neo4j graph with a separate file passage store; the CLI demo with no driver warnings |

Coverage: `./run.sh unit` measures `src/kg_poc` with branch coverage and fails below 88% (`fail_under` in `pyproject.toml`);
the unit tests alone reach 94%, and `./run.sh integration` appends to the same data, so the combined figure it prints
(the Neo4j adapters included) is 97%.

Static checks: `uv lock --check` (the lock file matches `pyproject.toml`), `ruff check` (rule sets E, F, W, I, B, UP, SIM, RUF, N, ANN, PT, RET, C4, PL, S, T20, ARG),
`ruff format --check`, and `mypy --strict` over `src`, `tests` and `scripts`.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/test-layers-dark.svg">
    <img src="docs/images/test-layers-light.svg" alt="The shared contract tests run against the in-memory and file adapters in the unit tests without Docker, and against Neo4j in the integration tests." width="528">
  </picture>
</p>

Integration tests run against a separate `neo4j-test` container on tmpfs, so `./run.sh test` never touches the demo
database. Latest local results on macOS (Apple silicon, Docker Desktop), 2026-11-29 (IST):

```text
$ uv lock --check       Resolved 22 packages
$ ruff check            All checks passed!
$ ruff format --check   395 files already formatted
$ mypy (strict)         Success: no issues found in 307 source files
unit                    1055 passed in 20.87s, coverage 94%
integration             28 passed in 34.41s, coverage 97% with the unit data
total elapsed           146 s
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
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/extension-points-dark.svg">
    <img src="docs/images/extension-points-light.svg" alt="Five places to swap in your own code: a document reader for a new format, a model-backed table extractor, a validation rule, a hosted embedder for the passage store, and a release gate." width="900">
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
- **A new domain:** the domain words live in `domain/` and `ontology.py`; the release, evidence and answering
  machinery does not depend on cooking.

## Project layout

```text
kg-neo4j-poc/
  run.sh                     entry point for every command
  docker-compose.yml         neo4j (demo volume) and neo4j-test (tmpfs, profile "test"); image pinned by digest, limits, healthcheck
  pyproject.toml, uv.lock    Python 3.12, uv, ruff, mypy strict, pytest
  .github/                   FUNDING.yml (the Sponsor button), ISSUE_TEMPLATE/ and pull_request_template.md
  SECURITY.md                how to report a security problem
  .pre-commit-config.yaml    optional local hooks
  backups/                   volume backups from ./run.sh backup (ignored by git)
  examples/walkthrough/      the small sample set for docs/walkthrough.md: toaster-v1/, toaster-v2/, queries/, output/ (real output of every step)
  data/datasets/
    v1/  catalog.csv, vocabulary.json, golden.json, manuals/ (2 Markdown, 1 PDF, 1 PNG)
    v2/  same, with manual MAN-600 version 3 (one temperature changes)
  src/kg_poc/
    domain/                  pure model: entities, evidence, UseInstruction, ontology contract, answers, releases
    ports.py                 every interface the core depends on
    ingest/                  catalog, dataset source, acquire, readers/, extract/, interpret, validate, passages, pipeline
    adapters/                Neo4j graph, passages, registry, health probe and connection; in-memory ones; clocks
    retrieval/               keyword and embedding scorers, in-memory and file passage stores
    answering/               router, release pinning, name resolution, one handler per intent, support check, evidence joiner, composer
    release/                 gates, fault injectors, candidate builder, switcher, release manager
    composition.py           composition root: picks the adapters (Neo4j or in-memory) and builds the App
    config.py                validated settings (one error lists every problem)
    logging_config.py        stderr logging, text or JSON
    wiring/                  builders per area (document intake, graph, search, answers, operations, first slice)
    cli.py, cli_release.py, cli_docs.py, cli_ops.py, cli_args.py, presenters.py, demo.py
  tests/
    contracts/               shared adapter contracts (graph, passages, registry)
    unit/                    1055 tests, no Docker (includes test_extension_points.py, test_architecture.py, test_run_script.py, test_production_readiness.py, test_docs.py, test_docs_accuracy.py, test_figures.py and test_walkthrough.py)
    integration/             28 tests against neo4j-test (includes test_production.py)
  scripts/
    make_sample_files.py     regenerates the sample PDF and PNG (reproducible hash)
    render_snapshots.py      terminal snapshots and findings tables from saved results
    render_diagrams.py       logo, social preview and every section figure (light and dark SVG, 2x PNG)
    render_release_graph.py  release-graph and sample-graph figures from a live Neo4j query (light and dark SVG, 2x PNG)
    visuals/                 shared drawing kit: palette, Tabler icons by concept, outlined Inter text, cards and arrows
    check_mermaid.sh         validate every Mermaid block in the docs with mermaid-cli
    capture_neo4j_browser.py Neo4j Browser screenshot (Playwright + installed Chrome)
    capture_readme_evidence.sh  recapture walkthrough output and redraw images
    capture_walkthrough.sh   run docs/walkthrough.md from a clean database and save the real output of each step
    walkthrough_trace.py     joins the manual file and the saved runs (passage ids, instruction ids, lines) for one end-to-end trace
    render_walkthrough_document.py  the manual as a page image, with and without the evidence lines marked
    sync_walkthrough.py      copies saved outputs and generated tables into docs/walkthrough.md
    localenv.py              reads ports and credentials from the environment, then .env, as run.sh does
  assets/vendor/             Tabler Icons (MIT), Inter and JetBrains Mono (SIL OFL) with their licenses
  docs/
    README.md                the documentation index: every page below, grouped by what you want to do
    walkthrough.md           one small use case end to end, step by step, with real output
    use-case.md              the use case in full: problem, data, demo questions, release story, real-domain mapping
    design-notes.md          why this example, scope decisions, coverage, technical findings
    operations.md            configuration, logging, health, backup and restore, upgrades, security notes, the weekly routine
    document-walkthrough.md  the document flow end to end: ANSWER, WARNING, PARTIAL and a decline, with real output
    flow/                    seven step-by-step guides, one per stage of the target architecture, with real input and output
    cli.md                   every command and option (generated from the parser, checked by a test)
    configuration.md         every environment variable with its default and accepted values (checked by a test)
    troubleshooting.md       what each error message and each held file means, and the fix
    glossary.md              article terms mapped to the names, files and commands of this project
    architecture.md          which package implements which stage, and the layering rule
    rollout.md               rollout phases 0 to 4, the four gates, the 17-decision register
    infrastructure.md        hosting pieces, scaling, cost, short answers, what could not be confirmed
    protection.md            malware scan, access-rule capture, personal data, the OWASP mapping and the red-team test
    answers.md               the answer ladder, the router paths and the checks on every claim
    article-coverage.md      every point of the two articles with its code, command and test
    document-types.md        every file type, its reader and its test
    entity-graph.md          ontology, extraction, merging and the review queue
    communities.md           communities and their reports
    search.md                keyword, vector, hybrid and rerank search
    running.md               running the POC and its operational limits
    images/                  README figures (light and dark SVG with 2x PNG), terminal snapshots, one Neo4j Browser capture,
                             and social-preview.png (upload it under Settings, Social preview)
  results/
    sample-demo-output.txt   full `./run.sh demo` output from the captured run
    summary.json             parsed numbers used by the terminal snapshots and findings tables
    findings.md              the findings tables shown in this README (generated, checked by a test)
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
hidden. The details of each "does" cell are in the [operations guide](docs/running.md); the checklist with honest statuses and the swaps a deployment needs are in [production readiness](docs/production-readiness.md).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/production-gap-dark.svg">
    <img src="docs/images/production-gap-light.svg" alt="This proof of concept compared with what a real deployment adds: a secret manager, per-service roles, TLS, metrics and alerts, off-site backups with restore drills, and a replicated cluster." width="900">
  </picture>
</p>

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

> [!WARNING]
> `./run.sh reset` deletes the demo volume and `.state/`. Back up first with `./run.sh backup` if you want to keep it.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/cleanup-states-dark.svg">
    <img src="docs/images/cleanup-states-light.svg" alt="The states of the local Neo4j. Up makes it running. Down makes it stopped, with the data kept. Reset from running or stopped deletes the data and leaves it clean. From clean, up starts it again and seed loads data. Removing the image is optional." width="776">
  </picture>
</p>

```bash
./run.sh down     # stop containers, keep the demo volume
./run.sh reset    # stop containers, delete the demo volume and .state/ (`./run.sh verify` also does this first)
rm -rf backups    # optional: saved volume backups, if you made any
docker image rm neo4j:2026.10.2-community-trixie   # optional, frees about 670 MB
```

## Related reading

This project is the local companion to a four-part knowledge graph series, which is still in draft:

1. "Navigating Knowledge Graphs: How to Decide, Model, and Build One for AI Agents"
2. "Graph Plus Documents: A Hybrid Design for Product-Label Questions"
3. "From PDF Pages to Graph Facts: Images, Tables, and Charts"
4. "A Document Intelligence Strategy for AgTech Questions"

A second two-article series, "Knowledge Graph on Neo4j" (Article 1: The Problem and Our Approach, Article 2: The Solution, Built Step by Step), describes a wider document system. [docs/article-coverage.md](docs/article-coverage.md) lists every point in those two articles and where this project shows it, with a status for each.

Parts 2 to 4 point here. Part 3 uses only the text-layer PDF case, and part 4 uses only the assertion-node and release
pointer parts. The published article
[A Knowledge Graph Is Not a Knowledge Base](https://medium.com/ai-that-ships/a-knowledge-graph-is-not-a-knowledge-base-how-i-navigate-one-for-ai-agents-224c1643a3df)
covers the same decision question for a general reader. Links to the series are added here when each part is
published. The design notes describe which ideas from the series are covered here, and which are not.

## Cite or reference

If you use or refer to this project, please cite it using [CITATION.cff](CITATION.cff).

## License, credits and support

Released under the [MIT license](LICENSE). Copyright (c) 2026 Santosh Shinde.

Credits: icons are [Tabler Icons](https://tabler.io/icons) (MIT), and text in the figures is set in
[Inter](https://rsms.me/inter/) and [JetBrains Mono](https://www.jetbrains.com/lp/mono/) (SIL Open Font License 1.1).
The files and their licenses are vendored in [`assets/vendor/`](assets/vendor/README.md). The figures are drawn in
code, and no company or product logo is used.

If this project helped you, you can support more work like it:

- [Sponsor on GitHub](https://github.com/sponsors/santoshshinde2012)
- [Buy Me a Coffee](https://buymeacoffee.com/santoshshin)
