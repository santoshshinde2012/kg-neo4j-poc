<div align="center">

<h1>Graph Plus Documents: A Local Neo4j Proof of Concept for Product-Label Questions</h1>

<p><strong>A Neo4j graph finds which labels apply. Label passages say what they mean. Every answer is joined to a passage that supports it, says what is missing when it cannot, and comes from one validated release.</strong></p>

<p>
<img alt="Python 3.12" src="https://img.shields.io/badge/python-3.12-3776AB?logo=python&logoColor=white">
<img alt="Neo4j 2026.10.2 Community" src="https://img.shields.io/badge/neo4j-2026.10.2%20community-4581C3?logo=neo4j&logoColor=white">
<img alt="neo4j driver 6.4" src="https://img.shields.io/badge/neo4j%20driver-6.4-4581C3">
<img alt="Lint: ruff" src="https://img.shields.io/badge/lint-ruff-261230">
<img alt="Types: mypy strict" src="https://img.shields.io/badge/types-mypy%20strict-2A6DB2">
<img alt="Tests: 69 unit and 11 integration passing" src="https://img.shields.io/badge/tests-69%20unit%20%2B%2011%20integration%20passing-2EA44F">
<img alt="Offline: no API keys" src="https://img.shields.io/badge/offline-no%20API%20keys-555">
<img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-lightgrey">
</p>

</div>

> **Placeholder data only.** Every product, crop, pest, ingredient, rate and market in this repository is invented
> ("Product A", "Crop B", "Pest C", "M1"). Nothing here is a real label, and nothing here is use advice.

## Contents

1. [The problem](#the-problem)
2. [What it shows](#what-it-shows)
3. [Architecture](#architecture)
4. [Graph model](#graph-model)
5. [Release protocol](#release-protocol)
6. [Quick start](#quick-start)
7. [Commands and sample output](#commands-and-sample-output)
8. [Configuration](#configuration)
9. [Test suite](#test-suite)
10. [Design (SOLID)](#design-solid)
11. [Extending it](#extending-it)
12. [Project layout](#project-layout)
13. [Scope and article coverage](#scope-and-article-coverage)
14. [Troubleshooting](#troubleshooting)
15. [Limits](#limits)
16. [Cleanup](#cleanup)
17. [License](#license)

## The problem

"Which products are labeled for crop B against pest C, and at what rate?" sounds like one question. It is two.

- **Which** is a relationship question: which products, crops, pests and label versions are connected. Vector search
  can return a passage that *sounds* relevant without establishing that the product is labeled for that crop, that
  the pest is a target, or that the passage belongs to the current label version.
- **What does it say** is a document question: the rate, its unit, its timing, its method and the footnote that
  qualifies it. Flattening that into graph properties loses the conditions; flattening it into separate
  product-to-crop and product-to-pest edges can combine instructions that never belonged together.

Getting both right raises harder problems than "use a graph and RAG":

1. A graph result and a passage can disagree. A citation helps only if it supports *this* claim.
2. An empty graph result means "no extracted assertion", not "no labeled use".
3. A rate depends on context (market, method). Without it, the honest answer is the conditional label entries, not a
   guessed number.
4. Footnotes, units and table rows that continue onto the next page are where meaning gets lost between a PDF page and
   a graph fact.
5. Refreshing the data by "delete, then load" leaves readers with an empty or half-loaded graph when a load fails.

This project runs the hybrid design end to end on a laptop, fully offline, and makes each of those behaviors
explicit and tested.

## What it shows

| Behavior | How the POC does it | Proven by |
|---|---|---|
| Graph answers "which" | Parameterized Cypher over a fixed `UseInstruction` pattern, pinned to one release | `test_which_question_is_answered_from_the_graph_with_citations`, Neo4j parity test |
| Documents answer "what does it say" | Full-text search scoped by the graph to the product's own label versions | `test_what_does_it_say_is_scoped_to_the_products_label` |
| One scoped assertion per instruction | `UseInstruction` node links product, crop, pest and label; rate, unit, method, timing, footnotes and evidence live on it | graph contract tests |
| Evidence identity | Every assertion and passage carries document version, SHA-256, page, section and row | `test_same_text_from_another_document_hash_is_not_support` |
| Assertion-to-passage support check | Passage must match the evidence identity and state the crop, pest, rate, unit, method, timing and each footnote | `test_support_check_names_each_mismatch` (6 cases) |
| Missing context is asked for | No market, or a product with different rates by method, returns `needs_context` with conditional entries | `test_rate_needs_market_and_method_before_it_is_stated` |
| Empty graph is not a "no" | `no_extracted_assertion` plus document leads clearly marked as unverified | `test_empty_graph_result_offers_leads_not_an_answer` |
| Ambiguity is visible | An alias matching two crops returns both candidates | `test_ambiguous_and_unknown_names_are_never_guessed` |
| Bad rows never reach answers | Contract validation holds rows with unknown units, unknown names, lost footnotes or out-of-range rates | `test_each_contract_rule_holds_a_bad_row_for_review` (7 rules) |
| Cross-page table, footnote kept | A PDF table continued on page 2 is merged only if compatible; its footnote qualifies page 1 rows | `test_cross_page_pdf_row_keeps_the_footnote_from_the_next_page` |
| Unsupported formats are reported | A scanned PNG label is listed as unsupported, never counted as extracted | `test_v1_build_publishes_valid_rows_and_reports_everything_else` |
| Candidate, validate, switch, rollback | Six release gates; a failed candidate never serves; pointer switch in one transaction; rollback to the last good release | `test_article_flow_and_release_protocol_on_neo4j` |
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
    MD --> EXT["MarkdownTableExtractor<br/>(step 3: parse facts)"]
    PDF --> EXT
    EXT --> CON["FragmentConsolidator<br/>(step 4: cross-page merge)"]
    CON --> INT["RowInterpreter<br/>mentions + candidate ids"]
    INT --> VAL{"ContractValidator"}
    VAL -->|fails a rule| HELD["held for review"]
    CON --> PB["PassageBuilder<br/>sections + table rows"]
  end

  subgraph OUT["Two outputs per release (step 5)"]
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

The use instruction is the intermediary node, as the article recommends, so a rate can never be combined with a crop
from another instruction.

```mermaid
%%{init: {"theme": "base", "themeVariables": {"fontFamily": "Inter, Arial, sans-serif", "primaryColor": "#ffffff", "primaryBorderColor": "#475569", "lineColor": "#64748b"}}}%%
flowchart LR
  U(["UseInstruction<br/>rate_text, unit, method, timing<br/>qualifier markers + texts<br/>doc_version_id, sha256, page, row<br/>passage_id, extraction_run"])
  U -->|FOR_PRODUCT| PR["Product"]
  U -->|ON_CROP| CR["Crop"]
  U -->|TARGETS| PE["Pest"]
  U -->|STATED_IN| LD["LabelDocument<br/>version, sha256"]
  PR -->|HAS_LABEL| LD
  PR -->|CONTAINS| AI["ActiveIngredient"]
  AL["Alias"] -->|NAMES| CR
  AL -->|NAMES| PE
```

- Every node carries `release_id`. Composite uniqueness constraints such as `(release_id, id)` and
  `(release_id, assertion_id)` keep re-runs idempotent and let a candidate sit beside the live release.
- The permitted relationships, their direction, required fields and allowed units live in one module,
  `src/kg_poc/domain/ontology.py`. The graph integrity gate fails a release that uses any other relationship type.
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

The six gates:

| Gate | Blocking | Checks |
|---|---|---|
| `document-coverage` | yes | every catalog document was read or explicitly reported unsupported |
| `review-queue` | no | how many rows were held and why, so the queue is visible at release time |
| `graph-integrity` | yes | counts written equal counts built, no instruction missing a relationship, contract relationship types only |
| `evidence-alignment` | yes | every published assertion is supported by a passage with the same evidence identity in this release |
| `retrieval-visibility` | yes | every document read is queryable in the candidate passage index (verified separately from the write) |
| `golden-questions` | yes | the dataset's reviewed questions return the expected status, products and rates against the candidate |

This is an application release protocol, not a transaction across stores. Candidates are invisible because every
read is scoped by a pinned release id. A release whose artifacts are not readable in every store cannot be switched
in, and a request whose pinned release becomes unreadable returns `evidence_unavailable` instead of mixing releases.

## Quick start

Requirements: Docker Desktop (or Docker Engine with the compose plugin), [uv](https://docs.astral.sh/uv/), and about
1 GB of free memory for Neo4j. No API keys, accounts or network access are needed after the image pull.

```bash
cd kg-neo4j-poc
./run.sh up      # pulls neo4j:2026.10.2-community-trixie, waits for the health check, creates constraints
./run.sh demo    # reset, seed v1, seven questions, a bad release, a good release, rollback
./run.sh test    # ruff, mypy --strict, 69 unit tests, 11 integration tests on a throwaway Neo4j
```

No Docker? `./run.sh offline-demo` runs the same walk-through on the in-memory adapters.

Neo4j Browser is at <http://localhost:17474> (user `neo4j`, password `kgpoc-local-only`, local container only).

## Commands and sample output

| Command | What it does |
|---|---|
| `./run.sh up` | start Neo4j, wait for health, create constraints and indexes |
| `./run.sh seed [v1\|v2]` | build, validate and activate a dataset |
| `./run.sh demo` | the full walk-through below |
| `./run.sh ask "<question>" [--market M1] [--method "Foliar spray"] [--timing ...] [--release R0001] [--json]` | one question |
| `./run.sh release build <dataset> [--fault ...] [--switch]` | build and validate a candidate beside the live release |
| `./run.sh release list \| active \| history \| switch <id> \| rollback \| discard <id>` | manage releases |
| `./run.sh ingest-report [v1\|v2]` | dry run: what would be published, held or reported unsupported |
| `./run.sh offline-demo` | the demo on in-memory adapters |
| `./run.sh check` / `unit` / `integration` / `test` | quality gates (output in `results/`) |
| `./run.sh status` / `logs` / `down` / `reset` | operations |

Supported question forms: `Which products are labeled for <crop> against <pest>[, and at what rate]?` and
`What does the <product> label say about <topic>?`. Anything else returns `unsupported_question`.

The complete demo output from a real run is in [`results/sample-demo-output.txt`](results/sample-demo-output.txt).
Excerpts:

**Seed v1: what was read, held and reported, then the gates**

```text
documents read: 3 ['LBL-A@2', 'LBL-D@1', 'LBL-K@1']
  reader markdown-text   LBL-A@2
  reader pdf-text-layer  LBL-D@1
  reader markdown-text   LBL-K@1
unsupported (reported, not extracted): 1
  - LBL-M@1 (labels/product-m-label-scan.png): no reader registered for '.png'
held for review (not published to the graph): 3
  - LBL-K@1 p.1 (Directions for use, row 2) [Crop B / Pest C / 1.2 lb/ac]: unit 'lb/ac' is not in the contract ['L/ha', 'g/ha', 'kg/ha', 'mL/ha']
  - LBL-K@1 p.1 (Directions for use, row 3) [Crop G / Pest H / 0.2 L/ha]: footnote F2 is cited but its text was not found in the table's pages
  - LBL-K@1 p.1 (Directions for use, row 4) [Crop G / Pest Q / 0.2 L/ha]: pest 'Pest Q' is not in the governed vocabulary
warnings: 1
  - LBL-K@1: label names 'Product K 5EC', catalog names 'Product K 5 EC'; catalog identity used, label text kept as evidence
release R0001  dataset=v1  schema=label-slice/1
  graph artifact   neo4j-graph:R0001
  passage artifact neo4j-fulltext:R0001
  validation:
    [PASS] document-coverage     3 read, 1 unsupported and reported
    [PASS] review-queue          3 instruction(s) held, 1 file(s) unsupported, 1 warning(s)
    [PASS] graph-integrity       7 instructions, 14 entities, 3 documents, contract relationships only
    [PASS] evidence-alignment    7/7 assertions supported
    [PASS] retrieval-visibility  3/3 documents queryable
    [PASS] golden-questions      7/7 passed
  activated: readers now use R0001 (previous: none)
```

**A rate without context: conditional entries, no stated rate**

```text
Q: Which products are labeled for Crop B against Pest C, and at what rate?
Status: needs_context (release R0001)
Conditional label entries (no rate is stated until the missing context is given):
  - Product A 250 SC: 0.5 L/ha, Foliar spray, timing 'At first sign of the pest', market M1 [F1: Do not apply more than two times per season (placeholder).]  <LBL-A@2 p.2 (Directions for use, row 1)>
  - Product D 10 WG: 0.2 kg/ha, Foliar spray, timing 'Early infestation', market M1  <LBL-D@1 p.1 (1. Directions for use, row 1)>
  - Product D 10 WG: 0.3 kg/ha, Soil drench, timing 'At planting', market M1 [F1: Apply once per season only (placeholder).]  <LBL-D@1 p.1 (1. Directions for use, row 2)>
Missing context:
  - market: labels are jurisdictional, so a rate needs the market it applies in
  - application method: Product D 10 WG has separate entries for Foliar spray and Soil drench
Note: Showing conditional label entries only. No application-specific rate is stated.
Unchecked: Additional sources a label can direct readers to (for example endangered species bulletins or state restrictions) are not indexed in this slice and were not checked.
```

**With market and method: graph and passage joined, each with its citation**

```text
$ ./run.sh ask "Which products are labeled for Crop B against Pest C, and at what rate?" --market M1 --method "Foliar spray"
Q: Which products are labeled for Crop B against Pest C, and at what rate?
Status: answered (release R0001)
Supported findings:
  - Product A 250 SC: 0.5 L/ha, Foliar spray, timing 'At first sign of the pest', market M1 [F1: Do not apply more than two times per season (placeholder).]  <LBL-A@2 p.2 (Directions for use, row 1)>
  - Product D 10 WG: 0.2 kg/ha, Foliar spray, timing 'Early infestation', market M1  <LBL-D@1 p.1 (1. Directions for use, row 1)>
```

**Documents first, scoped by the graph**

```text
Q: What does the Product A 250 SC label say about protective equipment?
Status: answered (release R0001)
Passages:
  - <LBL-A@2 p.1 (Protective equipment)> Protective equipment. Wear chemical-resistant gloves and eye protection when handling the concentrate (placeholder).
Note: Passages are quoted from LBL-A@2 only (scoped by the graph).
```

**A table row from page 2 of the PDF keeps footnote F1**

```text
Q: Which products are labeled for Crop G against Pest H, and at what rate?
Status: answered (release R0001)
Supported findings:
  - Product D 10 WG: 0.25 kg/ha, Foliar spray, timing 'Before canopy closure', market M1 [F1: Apply once per season only (placeholder).]  <LBL-D@1 p.2 (1. Directions for use, row 3)>
```

Product K also has a Crop G / Pest H row, but its footnote F2 lost its text, so it was held at ingestion and never
appears in an answer.

**Empty graph, ambiguous name**

```text
Q: Which products are labeled for Crop E against Pest Z?
Status: no_extracted_assertion (release R0001)
Passages:
  - <LBL-K@1 p.1 (Field observations)> Field observations. Crop E plots with Pest Z pressure are under observation. This label gives no use instruction for Pest Z (placeholder).
Note: No matching extracted assertion was found in this release. That is not evidence that no labeled use exists.
Note: Document search found 1 passage(s) naming both; they are leads for review, not a supported answer.

Q: Which products are labeled for Group BE crop against Pest C?
Status: ambiguous_name (release R0001)
Candidates:
  - 'Group BE crop': CROP-B (Crop B), CROP-E (Crop E)
```

**A bad candidate never serves; a good one does; rollback restores**

```text
release R0002  dataset=v2 (faults: stale-rate:P-A:0.5)  schema=label-slice/1
    [FAIL] evidence-alignment    6/7 assertions supported; first failures: LBL-A@3 p.2 (Directions for use, row 1): passage does not state the rate '0.5'
    [FAIL] golden-questions      5/7 passed; ...
  NOT activated: R0002 failed validation; readers still use the current release
active release is still R0001

release R0003  dataset=v2  schema=label-slice/1
    [PASS] evidence-alignment    7/7 assertions supported
    [PASS] golden-questions      7/7 passed
  activated: readers now use R0003 (previous: R0001)
  - Product A 250 SC: 0.6 L/ha, Foliar spray, ...  <LBL-A@3 p.2 (Directions for use, row 1)>

active release: R0001 (was R0003)
  - Product A 250 SC: 0.5 L/ha, Foliar spray, ...  <LBL-A@2 p.2 (Directions for use, row 1)>
```

Fault injectors for your own experiments: `--fault stale-rate:<PRODUCT_ID>:<RATE>` (one graph fact no longer matches
its passage) and `--fault drop-passages:<DOC_ID>` (an index sync that skipped a document).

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

Ports deliberately avoid 7474 and 7687 so the POC does not collide with another local Neo4j.

## Test suite

| Layer | Count | Needs Docker | What it covers |
|---|---|---|---|
| Unit | 69 | no | readers, extraction, consolidation, validation rules, passages, resolver, pipeline on both datasets, support check, router, every answer status, release manager, fault injection, scorers, file store, CLI, and the shared adapter contracts on in-memory and file adapters |
| Integration | 11 | yes (`neo4j-test`) | the same graph, passage and registry contracts on Neo4j; constraints and an online full-text index; hostile input; one-transaction writes; integrity gate; Neo4j answers equal in-memory answers; the full release protocol; Neo4j graph with a separate file passage store; the CLI demo with no driver warnings |

Static checks: `ruff check` (rule sets E, F, W, I, B, UP, SIM, RUF, N, ANN, PT, RET, C4, PL, S, T20, ARG),
`ruff format --check`, and `mypy --strict` over `src`, `tests` and `scripts`.

Integration tests run against a separate `neo4j-test` container on tmpfs, so `./run.sh test` never touches the demo
database. Latest local results on macOS (Apple silicon, Docker Desktop), run twice back to back:

```text
$ ruff check            All checks passed!
$ ruff format --check   75 files already formatted
$ mypy (strict)         Success: no issues found in 75 source files
unit                    69 passed
integration             11 passed
```

## Design (SOLID)

| Principle | Where it shows |
|---|---|
| **Single responsibility** | One job per class: `MarkdownTableExtractor` parses, `FragmentConsolidator` merges, `RowInterpreter` maps cells to drafts, `ContractValidator` decides publish or hold, `PassageSupportChecker` checks one claim against one passage, `EvidenceJoiner` retrieves and checks, `QuestionAnswerer` orchestrates, `TemplateAnswerComposer` renders, each release gate is its own class. |
| **Open/closed** | New readers register in `ReaderRegistry`; new validation rules are passed to `ContractValidator(rules=...)`; new passage stores are one entry in `PASSAGE_STORES`; new release gates are one `CheckFactory`; new faults implement `BuildFault`. Tests add a CSV reader and an extra validation rule without touching core code. |
| **Liskov substitution** | `tests/contracts/` defines the behavior every graph store, passage store and registry must share. The same suites pass on in-memory, file and Neo4j implementations, and an integration test asserts Neo4j answers equal in-memory answers for every golden question. |
| **Interface segregation** | Narrow ports: `EntityLookup`, `GuidanceQuery`, `GraphInspector` and `GraphWriter` are separate even though one Neo4j class implements all four. The answerer sees only `ReleaseReader` (two read methods), not the whole registry. |
| **Dependency inversion** | Core modules (`domain`, `ingest`, `answering`, `release`) import only `ports.py` and the domain. `composition.py` is the composition root; constructors are keyword-only and receive their collaborators. `domain/` imports nothing from infrastructure. |

Model and embedding steps sit behind ports with deterministic local defaults: `TableExtractor` (rule-based parser in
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

## Project layout

```text
kg-neo4j-poc/
  run.sh                     entry point for every command
  docker-compose.yml         neo4j (demo volume) and neo4j-test (tmpfs, profile "test")
  pyproject.toml, uv.lock    Python 3.12, uv, ruff, mypy strict, pytest
  data/datasets/
    v1/  catalog.csv, vocabulary.json, golden.json, labels/ (2 Markdown, 1 PDF, 1 PNG)
    v2/  same, with label LBL-A version 3 (one rate changes)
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
    unit/                    69 tests, no Docker
    integration/             11 tests against neo4j-test
  scripts/make_sample_files.py   regenerates the sample PDF and PNG (reproducible hash)
  docs/scope-and-article-notes.md
  results/sample-demo-output.txt
```

## Scope and article coverage

This POC is the companion to the draft "Graph Plus Documents: A Hybrid Design for Product-Label Questions" and covers
the parts of "From PDF Pages to Graph Facts" and "A Document Intelligence Strategy for AgTech Questions" that fit a
first slice. The section-by-section mapping, the scope decisions, and the points where the drafts and the POC differ
are in [docs/scope-and-article-notes.md](docs/scope-and-article-notes.md).

## Troubleshooting

| Symptom | Fix |
|---|---|
| `port 17687 is already in use` | another process holds the port: `NEO4J_BOLT_PORT=27687 ./run.sh up` (export the same variable for later commands) |
| `neo4j did not become healthy` | `./run.sh logs`; on low-memory machines lower the heap in `docker-compose.yml` |
| `neo4j is not running. Run ./run.sh up first.` | start the container, or use `./run.sh offline-demo` |
| `evidence_unavailable` on every question | no release is active yet: `./run.sh seed` |
| integration tests fail to connect | `./run.sh integration` starts `neo4j-test` itself; check port 17688 is free |

## Limits

- **Placeholder data, tiny scale.** Four labels, seven published instructions. No accuracy, latency or cost claim is
  made, and none should be inferred.
- **Deterministic stand-ins for model steps.** The table extractor only reads pipe tables whose header matches the
  contract. It does not interpret free text, charts or images. The PDF reader uses the embedded text layer, so
  scanned pages and complex layouts are reported, not read. There is no OCR and no multimodal page model.
- **Passage store is Neo4j full-text by default.** It is a separate artifact reached only through the passage ports,
  but it shares the server with the graph. Full-text `SEARCH` in Cypher 25 has no inner filter, so the release and
  document-version filter is applied to the top 10,000 hits; a production index needs per-release isolation or a
  pre-filtering store. `file-keyword` and `file-vector` give a genuinely separate store.
- **Release isolation by property.** Neo4j Community has one user database, so releases are separated by a
  `release_id` property that every query filters on, and old releases take space until discarded.
- **Not modeled yet:** permissions and authorization before retrieval, applicable time versus recorded time,
  source withdrawal and correction propagation, answer caches, endangered species bulletins and state restrictions,
  supersession rules beyond recording `supersedes_version`, and a governed merge workflow for entity resolution.
- **A CLI, not a service.** Each request resolves the active pointer once and passes that release id to every read, which
  is the property the design needs. There is no API server, concurrency testing or connection pool tuning.

## Cleanup

```bash
./run.sh down     # stop containers, keep the demo volume
./run.sh reset    # stop containers, delete the demo volume and .state/
docker image rm neo4j:2026.10.2-community-trixie   # optional, frees about 670 MB
```

## License

MIT. See [LICENSE](LICENSE).
