<div align="center">

<h1>Graph Plus Documents: A Local Neo4j Proof of Concept</h1>

<p><strong>A Neo4j graph finds which appliances, foods, modes and manual versions connect. Manual passages say what the
manual states. Every answer is checked against a passage that supports it, says what is missing when it cannot, and
comes from one validated release that can be rolled back.</strong></p>

<p>
<img alt="Python 3.12" src="https://img.shields.io/badge/python-3.12-3776AB?logo=python&logoColor=white">
<img alt="Neo4j 2026.10.2 Community" src="https://img.shields.io/badge/neo4j-2026.10.2%20community-4581C3?logo=neo4j&logoColor=white">
<img alt="neo4j driver 6.4" src="https://img.shields.io/badge/neo4j%20driver-6.4-4581C3">
<img alt="Lint: ruff" src="https://img.shields.io/badge/lint-ruff-261230">
<img alt="Types: mypy strict" src="https://img.shields.io/badge/types-mypy%20strict-2A6DB2">
<img alt="Tests: 70 unit and 12 integration" src="https://img.shields.io/badge/tests-70%20unit%20%2B%2012%20integration-2EA44F">
<img alt="Offline: no API keys" src="https://img.shields.io/badge/offline-no%20API%20keys-555">
<img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-lightgrey">
</p>

<p><a href="https://buymeacoffee.com/santoshshin"><img alt="Buy Me a Coffee" src="https://img.shields.io/badge/Buy%20Me%20a%20Coffee-support-FFDD00?logo=buymeacoffee&logoColor=black"></a></p>

</div>

> **Made-up data only.** Every appliance, model number, manual and setting here is invented ("Home Oven 600",
> "Compact Oven 450", "Air Fryer 300"). No real brand or product is used, and nothing here is cooking advice.

## Contents

1. [The problem](#the-problem)
2. [The example](#the-example)
3. [What it shows](#what-it-shows)
4. [Architecture](#architecture)
5. [Graph model](#graph-model)
6. [Release protocol](#release-protocol)
7. [Quick start](#quick-start)
8. [Commands and sample output](#commands-and-sample-output)
9. [Configuration](#configuration)
10. [Quality gates and CI](#quality-gates-and-ci)
11. [Design (SOLID)](#design-solid)
12. [Extending it](#extending-it)
13. [Project layout](#project-layout)
14. [Troubleshooting](#troubleshooting)
15. [Limits](#limits)
16. [Cleanup](#cleanup)
17. [Related reading](#related-reading)
18. [Cite or reference](#cite-or-reference)
19. [Support](#support)
20. [License](#license)

## The problem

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
4. Footnotes, units and tables that continue onto the next page are where meaning gets lost between a PDF page and a
   graph fact.
5. Refreshing the data by "delete, then load" leaves readers with an empty or half-loaded graph when a load fails.

This project runs the hybrid design end to end on a laptop, fully offline, and makes each of those behaviors
explicit and tested.

## The example

Kitchen appliances and their user manuals. Everyone has read a cooking guide table, so the patterns are easy to see:

| Appliance | Manual | What it demonstrates |
|---|---|---|
| Home Oven 600 | Markdown, version 2 (version 3 in dataset v2) | rows with footnotes, a cleaning section, a revision that changes 200 °C to 190 °C |
| Compact Oven 450 | two-page PDF | separate wire rack and baking tray entries, a cooking guide that continues onto page 2 with its footnote |
| Air Fryer 300 | Markdown | a °F row, a footnote with no text, an unknown mode, a name that differs from the catalog, a recipe "still being tested" |
| Steam Oven 700 | scanned PNG | a format with no reader, reported instead of silently skipped |

Why this example, and how each pattern maps to it, is in [docs/design-notes.md](docs/design-notes.md).

## What it shows

| Behavior | How the POC does it | Proven by |
|---|---|---|
| Graph answers "which" | Parameterized Cypher over a fixed `UseInstruction` pattern, pinned to one release | `test_which_question_is_answered_from_the_graph_with_citations`, Neo4j parity test |
| Documents answer "what does it say" | Full-text search scoped by the graph to the appliance's own manual versions | `test_what_does_it_say_is_scoped_to_the_appliances_manual` |
| One scoped assertion per row | A `UseInstruction` node links appliance, food, mode and manual; temperature, unit, accessory, cook time, footnotes and evidence live on it | graph contract tests |
| Evidence identity | Every assertion and passage carries manual version, SHA-256, page, section and row | `test_same_text_from_another_document_hash_is_not_support` |
| Assertion-to-passage support check | The passage must match the evidence identity and state the food, mode, temperature, unit, accessory, cook time and each footnote | `test_support_check_names_each_mismatch` (6 cases) |
| Missing context is asked for | No region, or an appliance with different temperatures per accessory, returns `needs_context` with conditional entries | `test_temperature_needs_region_and_accessory_before_it_is_stated` |
| An empty graph is not a "no" | `no_extracted_assertion` plus document leads clearly marked as unverified | `test_empty_graph_result_offers_leads_not_an_answer` |
| Ambiguity is visible | "Chicken" matches two foods; both are shown | `test_ambiguous_and_unknown_names_are_never_guessed` |
| Bad rows never reach answers | Contract validation holds rows with a unit outside the contract, unknown names, lost footnotes or implausible temperatures | `test_each_contract_rule_holds_a_bad_row_for_review` (7 rules) |
| Cross-page table, footnote kept | A PDF table continued on page 2 is merged only if compatible; its footnote qualifies page 1 rows | `test_cross_page_pdf_row_keeps_the_footnote_from_the_next_page` |
| Unsupported formats are reported | A scanned PNG manual is listed as unsupported, never counted as extracted | `test_v1_build_publishes_valid_rows_and_reports_everything_else` |
| Candidate, validate, switch, rollback | Six release gates; a failed candidate never serves; the pointer switches in one transaction; rollback restores the last good release | `test_full_flow_and_release_protocol_on_neo4j` |
| Store substitutability | One contract suite runs against in-memory, file and Neo4j adapters; Neo4j answers equal in-memory answers | `test_contracts_in_memory.py`, `test_neo4j_adapters.py`, `test_neo4j_answers_match_in_memory_answers` |
| Hostile input is data | Cypher and Lucene syntax in names and topics returns `unknown_name` and changes nothing | `test_hostile_input_is_data_not_query` |

## Architecture

```mermaid
%%{init: {"theme": "base", "themeVariables": {"fontFamily": "Inter, Arial, sans-serif", "fontSize": "14px", "primaryColor": "#ffffff", "primaryTextColor": "#0f172a", "primaryBorderColor": "#475569", "lineColor": "#64748b", "clusterBkg": "#f1f5f9", "clusterBorder": "#94a3b8"}}}%%
flowchart TB
  subgraph ING["Ingestion (build one candidate)"]
    CAT["catalog.csv<br/>vocabulary.json"] --> ACQ["LocalAcquirer<br/>hash + version"]
    ACQ --> REG{"ReaderRegistry"}
    REG -->|.md .txt| MD["MarkdownReader"]
    REG -->|.pdf| PDF["PdfTextReader"]
    REG -->|other| UNS["reported as unsupported"]
    MD --> EXT["MarkdownTableExtractor<br/>(parse the cooking guide)"]
    PDF --> EXT
    EXT --> CON["FragmentConsolidator<br/>(cross-page merge)"]
    CON --> INT["RowInterpreter<br/>mentions + candidate ids"]
    INT --> VAL{"ContractValidator"}
    VAL -->|fails a rule| HELD["held for review"]
    CON --> PB["PassageBuilder<br/>sections + table rows"]
  end

  subgraph OUT["Two outputs per release"]
    G[("Neo4j graph<br/>release-scoped nodes")]
    P[("Passage store<br/>Neo4j full-text, file or memory")]
  end
  VAL -->|valid| G
  PB --> P

  subgraph REL["Release manager"]
    CHK["6 release gates"] --> PTR[("ActivePointer<br/>+ append-only events")]
  end
  G --> CHK
  P --> CHK

  subgraph ANS["Answering (pins one release per request)"]
    Q["question + context"] --> RT["PatternRouter"]
    RT --> RES["resolve names<br/>(ambiguity visible)"]
    RES --> GQ["GuidanceQuery<br/>parameterized Cypher"]
    GQ --> EJ["EvidenceJoiner<br/>scoped retrieval + support check"]
    EJ --> CMP["AnswerComposer"]
  end
  PTR -.pinned release id.-> RT
  G -.-> GQ
  P -.-> EJ
```

Each box is a small class behind a port in `src/kg_poc/ports.py`. `src/kg_poc/composition.py` is the only module that
names concrete classes.

## Graph model

The use instruction is the intermediary node, so a temperature can never be combined with a food from another row.

```mermaid
%%{init: {"theme": "base", "themeVariables": {"fontFamily": "Inter, Arial, sans-serif", "primaryColor": "#ffffff", "primaryBorderColor": "#475569", "lineColor": "#64748b"}}}%%
flowchart LR
  U(["UseInstruction<br/>temperature, unit, accessory, cook time<br/>footnote markers + texts<br/>doc_version_id, sha256, page, row<br/>passage_id, extraction_run"])
  U -->|FOR_APPLIANCE| AP["Appliance"]
  U -->|FOR_FOOD| FO["Food"]
  U -->|IN_MODE| MO["Mode"]
  U -->|STATED_IN| MA["Manual<br/>version, sha256"]
  AP -->|HAS_MANUAL| MA
  AP -->|HAS_FEATURE| FE["Feature"]
  AL["Alias"] -->|NAMES| FO
  AL -->|NAMES| MO
```

- Every node carries `release_id`. Composite uniqueness constraints such as `(release_id, id)` and
  `(release_id, assertion_id)` keep re-runs idempotent and let a candidate sit beside the live release.
- The permitted relationships, their direction, required fields, allowed units and plausible temperature bounds live
  in one module, `src/kg_poc/domain/ontology.py`. The graph integrity gate fails a release that uses any other
  relationship type.
- `Alias` is a lookup aid for name resolution, not domain meaning. A shared alias points at two entities, so ambiguity
  is a query result instead of a silent choice.

## Release protocol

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

## Quick start

Requirements: Docker Desktop (or Docker Engine with the compose plugin), [uv](https://docs.astral.sh/uv/), and about
1 GB of free memory for Neo4j. No API keys, accounts or network access are needed after the image pull.

```bash
cd kg-neo4j-poc
./run.sh up      # pulls neo4j:2026.10.2-community-trixie, waits for the health check, creates constraints
./run.sh demo    # reset, seed v1, seven questions, a bad release, a good release, rollback
./run.sh test    # ruff, mypy --strict, 70 unit tests, 12 integration tests on a throwaway Neo4j
```

No Docker? `./run.sh offline-demo` runs the same walk-through on the in-memory adapters.

Neo4j Browser is at <http://localhost:17474> (user `neo4j`, password `kgpoc-local-only`, local container only).

## Commands and sample output

| Command | What it does |
|---|---|
| `./run.sh up` | start Neo4j, wait for health, create constraints and indexes |
| `./run.sh seed [v1\|v2]` | build, validate and activate a dataset |
| `./run.sh demo` | the full walk-through below |
| `./run.sh ask "<question>" [--region EU] [--accessory "Wire rack"] [--cook-time ...] [--release R0001] [--json]` | one question |
| `./run.sh release build <dataset> [--fault ...] [--switch]` | build and validate a candidate beside the live release |
| `./run.sh release list \| active \| history \| switch <id> \| rollback \| discard <id>` | manage releases |
| `./run.sh ingest-report [v1\|v2]` | dry run: what would be published, held or reported unsupported |
| `./run.sh offline-demo` | the demo on in-memory adapters |
| `./run.sh check` / `unit` / `integration` / `test` | quality gates (output in `results/`) |
| `./run.sh status` / `logs` / `down` / `reset` | operations |

Supported question forms:

- `Which appliances can cook <food> in <mode> mode[, and at what temperature]?`
- `What does the <appliance> manual say about <topic>?`

Anything else returns `unsupported_question`. The complete output of a real run is in
[`results/sample-demo-output.txt`](results/sample-demo-output.txt). Excerpts follow; the `Unchecked:` line that ends
every answer is shown once.

**Seed v1: what was read, held and reported, then the gates**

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

**The graph answers "which"**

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

**A temperature without context: conditional entries, no stated temperature**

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

**With region and accessory: graph and passage joined, each with its citation**

```text
$ ./run.sh ask "Which appliances can cook Chicken wings in Convection mode, and at what temperature?" --region EU --accessory "Wire rack"
Q: Which appliances can cook Chicken wings in Convection mode, and at what temperature?
Status: answered (release R0001)
Supported findings:
  - Compact Oven 450: 210 °C, Wire rack, cook time '20 to 25 minutes', region EU  <MAN-450@1 p.1 (1. Cooking guide, row 1)>
  - Home Oven 600: 200 °C, Wire rack, cook time '25 to 30 minutes', region EU [F1: Preheat the oven for 10 minutes first.]  <MAN-600@2 p.2 (Cooking guide, row 1)>
```

**Documents first, scoped by the graph**

```text
Q: What does the Home Oven 600 manual say about cleaning?
Status: answered (release R0001)
Passages:
  - <MAN-600@2 p.1 (Cleaning)> Cleaning. Let the oven cool before cleaning. Wipe the inside with a damp cloth. Do not use abrasive pads on the glass door.
Note: Passages are quoted from MAN-600@2 only (scoped by the graph).
```

**A table row from page 2 of the PDF keeps footnote F1**

```text
Q: Which appliances can cook Toast in Grill mode, and at what temperature?
Status: answered (release R0001)
Supported findings:
  - Compact Oven 450: 230 °C, Wire rack, cook time '3 to 4 minutes', region EU [F1: Preheat the oven for 5 minutes first.]  <MAN-450@1 p.2 (1. Cooking guide, row 3)>
```

The Air Fryer 300 also has a Toast / Grill row, but its footnote F2 has no text, so it was held at ingestion and never
appears in an answer.

**Empty graph, ambiguous name**

```text
Q: Which appliances can cook Whole chicken in Rotisserie mode?
Status: no_extracted_assertion (release R0001)
Passages:
  - <MAN-300@1 p.1 (Recipes in testing)> Recipes in testing. Whole chicken in Rotisserie mode is still being tested. This manual gives no setting for Rotisserie yet.
Note: No matching extracted assertion was found in this release. That is not evidence that the manual has no such instruction.
Note: Document search found 1 passage(s) naming both; they are leads for review, not a supported answer.

Q: Which appliances can cook Chicken in Convection mode?
Status: ambiguous_name (release R0001)
Candidates:
  - 'Chicken': FOOD-CHICKEN-WINGS (Chicken wings), FOOD-WHOLE-CHICKEN (Whole chicken)
Note: 'Chicken' matches 2 Food entities; choose one instead of letting us guess.
```

**A bad candidate never serves; a good one does; rollback restores**

```text
release R0002  dataset=v2 (faults: stale-temperature:HO-600:200)  schema=manual-slice/1
    [FAIL] evidence-alignment    6/7 assertions supported; first failures: MAN-600@3 p.2 (Cooking guide, row 1): passage does not state the temperature '200'
    [FAIL] golden-questions      5/7 passed; ...
  NOT activated: R0002 failed validation; readers still use the current release
active release is still R0001

release R0003  dataset=v2  schema=manual-slice/1
    [PASS] evidence-alignment    7/7 assertions supported
    [PASS] golden-questions      7/7 passed
  activated: readers now use R0003 (previous: R0001)
  - Home Oven 600: 190 °C, Wire rack, cook time '25 to 30 minutes', region EU [F1: Preheat the oven for 10 minutes first.]  <MAN-600@3 p.2 (Cooking guide, row 1)>

active release: R0001 (was R0003)
  - Home Oven 600: 200 °C, Wire rack, cook time '25 to 30 minutes', region EU [F1: Preheat the oven for 10 minutes first.]  <MAN-600@2 p.2 (Cooking guide, row 1)>
```

Fault injectors for your own experiments: `--fault stale-temperature:<APPLIANCE_ID>:<TEMPERATURE>` (one graph fact no
longer matches its passage) and `--fault drop-passages:<DOC_ID>` (an index sync that skipped a document).

## Configuration

| Variable | Default | Meaning |
|---|---|---|
| `NEO4J_URI` | `bolt://localhost:17687` | demo database |
| `NEO4J_PASSWORD` | `kgpoc-local-only` | local container password (also read by `docker-compose.yml`) |
| `NEO4J_BOLT_PORT` / `NEO4J_HTTP_PORT` | `17687` / `17474` | host ports, bound to 127.0.0.1 |
| `NEO4J_TEST_URI` / `NEO4J_TEST_BOLT_PORT` | `bolt://localhost:17688` / `17688` | throwaway test database |
| `KG_PASSAGE_STORE` | `neo4j-fulltext` | `neo4j-fulltext`, `file-keyword`, `file-vector` (hashing embedder), `memory-keyword`, `memory-vector` |
| `KG_BACKEND` | `neo4j` | `neo4j` or `memory` |
| `KG_STATE_DIR` | `.state/` | where file passage stores write one JSON file per release |

The ports avoid 7474 and 7687 on purpose, so the POC does not collide with another local Neo4j. Copy `.env.example`
to `.env` to change them.

## Quality gates and CI

| Layer | Count | Needs Docker | What it covers |
|---|---|---|---|
| Unit | 70 | no | readers, extraction, consolidation, validation rules, passages, resolver, pipeline on both datasets, support check, router, every answer status, release manager, fault injection, scorers, file store, CLI, and the shared adapter contracts on in-memory and file adapters |
| Integration | 12 | yes (`neo4j-test`) | the same graph, passage and registry contracts on Neo4j; constraints and an online full-text index; hostile input; one-transaction writes; the integrity gate; reset after a schema change; Neo4j answers equal in-memory answers; the full release protocol; a Neo4j graph with a separate file passage store; the CLI demo with no driver warnings |

Static checks: `ruff check` (rule sets E, F, W, I, B, UP, SIM, RUF, N, ANN, PT, RET, C4, PL, S, T20, ARG),
`ruff format --check`, and `mypy --strict` over `src`, `tests` and `scripts`.

Integration tests run against a separate `neo4j-test` container on tmpfs, so `./run.sh test` never touches the demo
database. Latest local results on macOS (Apple silicon, Docker Desktop), run twice back to back:

```text
$ ruff check            All checks passed!
$ ruff format --check   75 files already formatted
$ mypy (strict)         Success: no issues found in 75 source files
unit                    70 passed
integration             12 passed
```

**CI.** [`.github/workflows/ci.yml`](.github/workflows/ci.yml) runs the same checks on GitHub Actions with Neo4j as a
service container. It runs only on pull requests (documentation-only changes are skipped) and on manual dispatch,
which keeps Actions minutes low. Optional local hooks are in [`.pre-commit-config.yaml`](.pre-commit-config.yaml);
see [CONTRIBUTING.md](CONTRIBUTING.md).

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

## Extending it

- **A model-backed extractor:** implement `TableExtractor.extract(doc, pages) -> list[TableFragment]` and pass it to
  `build_pipeline`. Consolidation, validation and the support check do not change.
- **A hosted embedding model:** implement `Embedder` and register `"file-myembed": lambda s, _d:
  FilePassageStore(s.state_dir / "passages", EmbeddingScorer(MyEmbedder()))` in `PASSAGE_STORES`.
- **A new format:** implement `DocumentReader` (`name`, `suffixes`, `read`) and add it to `DEFAULT_READERS`.
- **A new gate:** write a class with `name` and `run(release_id) -> CheckResult`, then add a factory in
  `default_check_factories`.
- **A new domain:** the domain words live in `domain/` and `ontology.py`; the release, evidence and answering
  machinery does not depend on cooking.

## Project layout

```text
kg-neo4j-poc/
  run.sh                     entry point for every command
  docker-compose.yml         neo4j (demo volume) and neo4j-test (tmpfs, profile "test")
  pyproject.toml, uv.lock    Python 3.12, uv, ruff, mypy strict, pytest
  .github/                   CI workflow (pull requests and manual dispatch) and FUNDING.yml
  .pre-commit-config.yaml    optional local hooks
  data/datasets/
    v1/  catalog.csv, vocabulary.json, golden.json, manuals/ (2 Markdown, 1 PDF, 1 PNG)
    v2/  same, with manual MAN-600 version 3 (one temperature changes)
  src/kg_poc/
    domain/                  pure model: entities, evidence, UseInstruction, ontology contract, answers, releases
    ports.py                 every interface the core depends on
    ingest/                  catalog, acquire, readers/, extract/, interpret, validate, passages, pipeline
    adapters/                Neo4j graph, passages and registry; in-memory graph and registry; clocks
    retrieval/               keyword and embedding scorers, in-memory and file passage stores
    answering/               router, support check, evidence joiner, answer service, composer
    release/                 gates, fault injectors, release manager
    composition.py           composition root
    cli.py, presenters.py, demo.py
  tests/
    contracts/               shared adapter contracts (graph, passages, registry)
    unit/                    70 tests, no Docker
    integration/             12 tests against neo4j-test
  scripts/make_sample_files.py   regenerates the sample PDF and PNG (reproducible hash)
  docs/design-notes.md       why this example, scope decisions, coverage, technical findings
  results/sample-demo-output.txt
```

## Troubleshooting

| Symptom | Fix |
|---|---|
| `port 17687 is already in use` | another process holds the port: `NEO4J_BOLT_PORT=27687 ./run.sh up` (export the same variable for later commands) |
| `neo4j did not become healthy` | `./run.sh logs`; on low-memory machines lower the heap in `docker-compose.yml` |
| `neo4j is not running. Run ./run.sh up first.` | start the container, or use `./run.sh offline-demo` |
| `error: cannot reach Neo4j at ...` | the CLI could not connect; check `./run.sh status` and `NEO4J_URI` |
| `evidence_unavailable` on every question | no release is active yet: `./run.sh seed` |
| integration tests fail to connect | `./run.sh integration` starts `neo4j-test` itself; check port 17688 is free |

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
  which is the property the design needs. There is no API server, concurrency testing or connection pool tuning.

## Cleanup

```bash
./run.sh down     # stop containers, keep the demo volume
./run.sh reset    # stop containers, delete the demo volume and .state/
docker image rm neo4j:2026.10.2-community-trixie   # optional, frees about 670 MB
```

## Related reading

This project accompanies a knowledge graph article series: "Graph Plus Documents", "From PDF Pages to Graph Facts"
and "A Document Intelligence Strategy". The design notes describe which ideas from the series are covered here.

## Cite or reference

If you use or refer to this project, please cite it using [CITATION.cff](CITATION.cff). The code lives at
<https://github.com/santoshshinde2012/kg-neo4j-poc>.

## Support

If this project helped you, you can support more work like it:

- [Sponsor on GitHub](https://github.com/sponsors/santoshshinde2012)
- [Buy Me a Coffee](https://buymeacoffee.com/santoshshin)

## License

MIT. See [LICENSE](LICENSE).
