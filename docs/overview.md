# The project in depth

The use case, why a graph and documents together, the architecture of the first slice, what it proves and the saved results. The [README](../README.md) is the short tour of the workflow; this page is the long form.

## The use case

**The problem.** Many products have many manuals, and one question rarely has one answer. "At what temperature can I
cook chicken wings in convection mode?" depends on the model, the region the manual was written for, the accessory
in use, the mode, and the footnote on that table row. Manuals are also revised, so yesterday's correct number can
become today's wrong one. A system that answers confidently without proof, guesses missing context, or serves a stale
number is worse than no system.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/use-case-dark.svg">
    <img src="images/use-case-light.svg" alt="A question goes to graph facts, manual text, an evidence check and a cited answer, with side exits for an ambiguous name, missing context and nothing found. A new manual becomes a candidate, passes six gates, goes live and can be rolled back." width="900">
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
[docs/use-case.md](use-case.md), including how the same pattern maps to regulated product labels.

> [!TIP]
> **Want the full guide?** [docs/walkthrough.md](walkthrough.md) is the one page to read first. It follows one
> appliance, one short manual and one new version through every step (extract, build, six gates, graph, questions, a
> refusal, a bad release, a good one and a rollback). It shows real Neo4j Browser screenshots of the graph, schema,
> search and release switch, the real Cypher behind one answer, and ends with the advantages, the limits and when to use
> it. The sample set is in [`examples/walkthrough/`](../examples/walkthrough).

**Where an answer comes from.** The walkthrough works from one made-up manual of 24 lines. The answer to "at what
temperature can I toast a bagel, in the EU, on the wire rack?" rests on line 17 of that file and its footnote on line 21.
The picture marks them, and also the second fact that the question leaves out and the row that was held for review.
[The walkthrough](walkthrough.md#74-follow-one-document-end-to-end) follows that one document from the file, through
its passages, the graph, the six gates and the evidence check, to the cited answer, with every identifier taken from the
real run.

<p align="center">
  <img src="images/walkthrough/doc-manual-evidence.svg" alt="The sample manual with line numbers. Line 17 of the cooking guide table and its footnote on line 21 are highlighted as the evidence for the answer. Lines 12 and 15 give them meaning. Line 18 is a second fact that is not used, and line 19 is held for review." width="820">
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
    <source media="(prefers-color-scheme: dark)" srcset="images/graph-plus-documents-dark.svg">
    <img src="images/graph-plus-documents-light.svg" alt="Which things are connected is answered by the graph. What does it say is answered by manual passages. A support check compares both before one cited answer is given." width="900">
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
    <source media="(prefers-color-scheme: dark)" srcset="images/architecture-dark.svg">
    <img src="images/architecture-light.svg" alt="run.sh and the CLI call the core: ingest, release manager, six gates and the ask service. The core depends only on ports. Adapters implement the ports: Neo4j graph, passages and registry in Docker, files on disk, and in-memory stores." width="900">
  </picture>
</p>

Each card is a small class behind a port in `src/kg_poc/ports.py`. `src/kg_poc/composition.py` is the only module that
names concrete classes, so a store is swapped by changing one line there.

### The seven stages

The document-intelligence layer follows the target architecture: business sources, intake, content extraction,
understanding, graph building, knowledge stores, and use and operate. The stage checklist in
[docs/stage-checklist.md](stage-checklist.md) lists every box below with its code, command and test, and the [step-by-step guides](flow/README.md) walk one sample (a mixed PDF and a contract) through all seven stages with the real input and output of every box.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/stage-map-dark.svg">
    <img src="images/stage-map-light.svg" alt="The seven stages of the architecture, left to right: business sources, intake, content extraction, understanding, graph building, knowledge stores, and use and operate, with every box in each stage." width="900">
  </picture>
</p>

### Asking a question

Every request pins one release and passes its id to every read. The answer carries one of eight statuses, and each
status has a reason:

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/answer-statuses-dark.svg">
    <img src="images/answer-statuses-light.svg" alt="The eight answer statuses. Answered is the only one that states a finding. Needs context, ambiguous name and unknown name ask for more. No extracted assertion, withheld and evidence unavailable say there is nothing to prove an answer. Unsupported question is out of scope." width="900">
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
    <source media="(prefers-color-scheme: dark)" srcset="images/question-flow-dark.svg">
    <img src="images/question-flow-light.svg" alt="How one question is answered. Neo4j pins the active release, matches names, looks up the graph and searches the passage text. The application reads the question, checks that the passage supports the graph fact, and writes a cited answer. A question can stop early with a status: evidence unavailable, unsupported question, unknown or ambiguous name, no extracted assertion, withheld, or needs context." width="900">
  </picture>
</p>

### Graph model

The use instruction is the intermediary node, so a temperature can never be combined with a food from another row.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/graph-model-dark.svg">
    <img src="images/graph-model-light.svg" alt="Graph model. A use instruction points to its food, its mode, its appliance and the manual that states it. An appliance points to its manual and to its features." width="900">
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
    <source media="(prefers-color-scheme: dark)" srcset="images/release-graph-dark.svg">
    <img src="images/release-graph-light.svg" alt="In release R0001, three use instructions for Chicken wings in Convection mode. Two point to Compact Oven 450 and its manual MAN-450@1, one to Home Oven 600 and its manual MAN-600@2. The appliances point to their features." width="860">
  </picture>
</p>

A real Neo4j Browser view of the same release, captured from the running database after the walkthrough below, in the
light and the dark theme:

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/walkthrough/browser-demo-graph-dark.png">
    <img src="images/walkthrough/browser-demo-graph-light.png" alt="Neo4j Browser graph of 9 nodes and 12 relationships for Chicken wings in Convection mode in release R0001: three green use instruction nodes, the blue appliance nodes they apply to, their features and manuals" width="860">
  </picture>
</p>

Query `examples/walkthrough/queries/view-demo-graph.cypher`; the Browser draws 9 nodes and 12 relationships
(`uv run python scripts/view_counts.py` on that file prints the count; the saved result is
`results/walkthrough/view-counts-demo-graph.txt`).

Redraw the figures with `uv run python scripts/render_diagrams.py` and
`uv run python scripts/render_release_graph.py` (add `--sample` for the walkthrough graph). Recapture the Browser pictures
against a running demo database with
`uv run --with playwright --with pillow python scripts/capture_walkthrough_browser.py --state demo` (uses the installed
Chrome at <http://127.0.0.1:17474/browser/>).

### Release protocol

A release is built beside the live one, checked by six gates, and switched in with one pointer change.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/release-lifecycle-dark.svg">
    <img src="images/release-lifecycle-light.svg" alt="The life of a release. A build starts as a candidate. If the gates pass it is validated, a switch makes it active, and a later release makes it retired. A rollback makes a retired release active again. A candidate whose gate fails is marked failed. Failed and retired releases can be discarded." width="776">
  </picture>
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/gates-dark.svg">
    <img src="images/gates-light.svg" alt="Six release gates run in order: document coverage, review queue (reports only), graph integrity, evidence alignment, retrieval visibility and golden questions. If every blocking gate passes the release goes live, otherwise it is kept out." width="900">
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
| Core code never imports an adapter | Only `composition.py` and `wiring/` name Neo4j, file or in-memory classes | `test_core_modules_import_no_adapter_driver_or_composition`, `test_only_the_composition_root_and_wiring_name_concrete_adapters` |
| Hostile input is data | Cypher and Lucene syntax in names and topics returns `unknown_name` and changes nothing | `test_hostile_input_is_data_not_query` |

## Results at a glance

Numbers are from a clean run on 2026-11-29 (IST), saved in `results/sample-demo-output.txt` and
`results/walkthrough/`. The pass or fail outcome is stable across reruns. Created-at timestamps in the
command output are in UTC.

The whole release story in one picture: the first release goes live, a bad build is kept out by two gates, a fixed build goes live, and a rollback restores the first one.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/release-story-dark.svg">
    <img src="images/release-story-light.svg" alt="Release story in four steps. The first release passes all six gates and goes live. A bad build fails the evidence alignment and golden questions gates and is kept out. A fixed build passes and goes live with the new value. A rollback makes the first release live again." width="900">
  </picture>
</p>

**Headline numbers**

- R0001 (v1): all 6 gates PASS, activated; Home Oven 600 convection is 200 °C
- R0002 (v2, `stale-temperature:HO-600:200`): evidence-alignment FAIL 6/7, golden-questions FAIL 5/7, not activated
- R0003 (v2): all 6 gates PASS, activated; Home Oven 600 convection is 190 °C
- Rollback restored R0001 (was R0003) and the 200 °C answer
- Ingest of v1: 3 manuals read, 1 unsupported PNG, 3 rows held, 1 catalog/manual name warning
- Tests: 1646 unit and docs in 91 s and 59 integration in 116 s (5 opt-in Ollama tests skipped), 390 s for the whole `./run.sh verify` on a busy machine; coverage 95% (unit) and 97% (with integration); ruff clean on 430 files and mypy strict on 429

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
| Quality gates | `ruff check` all passed; `ruff format --check` 430 files already formatted; `mypy --strict` no issues in 429 source files; 1646 unit and docs passed in 91 s; 59 integration passed in 116 s (5 opt-in Ollama tests skipped); coverage 95% (unit) and 97% (unit plus integration); total elapsed 317 s |

</details>

The terminal images are drawn by `scripts/render_snapshots.py` from `results/sample-demo-output.txt` and
`results/walkthrough/`, and a test keeps the tables above identical to `results/findings.md`. Regenerate them after a new run with
`uv run python scripts/render_snapshots.py`. To recapture command output first, run
`scripts/capture_readme_evidence.sh` against a seeded demo database.
