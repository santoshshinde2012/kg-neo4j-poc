<div align="center">

<img src="docs/images/logo.svg" alt="Graph Plus Documents logo" width="88" height="88">

<h1>Graph Plus Documents</h1>

<p><strong>Cited answers from a Neo4j graph and document passages, released like software.</strong><br>
A local proof of concept: runs on a laptop, needs no API keys.</p>

<p>
<a href="https://www.python.org/"><img alt="Python 3.12" src="https://img.shields.io/badge/python-3.12-3776AB?style=flat-square&logo=python&logoColor=white"></a>
<a href="https://neo4j.com/"><img alt="Neo4j 2026.10 Community" src="https://img.shields.io/badge/neo4j-2026.10_community-018BFF?style=flat-square&logo=neo4j&logoColor=white"></a>
<a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-blue?style=flat-square"></a>
</p>

<p>
<img alt="Tests: 1099 unit and 28 integration passing" src="https://img.shields.io/badge/tests-1099_unit_%2B_28_integration-2EA44F?style=flat-square">
<img alt="Coverage: 94 percent" src="https://img.shields.io/badge/coverage-94%25-2EA44F?style=flat-square">
<a href="https://docs.astral.sh/ruff/"><img alt="Code style: ruff" src="https://img.shields.io/badge/code_style-ruff-261230?style=flat-square&logo=ruff&logoColor=D7FF64"></a>
<img alt="Types: mypy strict" src="https://img.shields.io/badge/types-mypy_strict-2A6DB2?style=flat-square">
</p>

<p>
<a href="#the-workflow-at-a-glance">Workflow</a> ·
<a href="#the-workflow-stage-by-stage">Stages</a> ·
<a href="#the-release-workflow-around-it">Release</a> ·
<a href="#run-it">Run it</a> ·
<a href="#every-walkthrough-and-diagram">Walkthroughs and diagrams</a> ·
<a href="docs/README.md">Docs index</a> ·
<a href="CONTRIBUTING.md">Contributing</a>
</p>

</div>

> [!NOTE]
> **Made-up data only.** Every appliance, model number, manual and setting here is invented ("Home Oven 600",
> "Compact Oven 450", "Air Fryer 300"). No real brand or product is used, and nothing here is cooking advice.

## What it does

Files of many types go in; a question gets a cited answer, or an honest "could not answer". A Neo4j graph says what is
connected, document passages say what the sources state, and an answer is shown only when its passage supports it.
New content becomes a numbered release that is checked beside the live one, switched on in one step and rolled back in
one step. Everything runs on a laptop and needs no API keys.

## The workflow at a glance

One picture of the approach, then the seven stages of the architecture, then the thirteen steps one PDF takes from the
file to a cited answer and its removal.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/approach-dark.svg">
    <img src="docs/images/approach-light.svg" alt="The approach in one picture: files go through a front door and readers, typed blocks, clean chunks, one Neo4j database for the knowledge base and the graph, retrieval and the answer ladder, with security, quality and operations across every step." width="900">
  </picture>
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/stage-map-dark.svg">
    <img src="docs/images/stage-map-light.svg" alt="The seven stages of the architecture, left to right: business sources, intake, content extraction, understanding, graph building, knowledge stores, and use and operate, with every box in each stage." width="900">
  </picture>
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/one-pdf/one-pdf-journey-dark.svg">
    <img src="docs/images/one-pdf/one-pdf-journey-light.svg" alt="The end-to-end journey of one PDF into a knowledge graph in thirteen stages: the input PDF, scan, parse, chunk, embed, extract, resolve, load into Neo4j, visualize, retrieve, answer with citations, evaluate, and re-run, update or remove." width="900">
  </picture>
</p>

The same sample goes through every stage in the [document flow](docs/flow/README.md), with the real input, command and
output of each step. [One PDF into a knowledge graph](docs/one-pdf-journey.md) follows a single file through all thirteen
steps. The [stage checklist](docs/stage-checklist.md) maps every box to its code, command and test.

### How the seven stages and the thirteen steps line up

| Document flow (7 stages) | One PDF (13 stages) | Command that does it | What comes out |
|---|---|---|---|
| 1. [Business sources](docs/flow/01-business-sources.md) | [1. Input](docs/one-pdf-journey.md#stage-1-the-input-pdf-and-its-content-types) | the files and `manifest.json` in a folder | files to check |
| 2. [Intake](docs/flow/02-intake.md) | [2. Scan](docs/one-pdf-journey.md#stage-2-scan-and-intake) | `./run.sh docs ingest <folder>` | an accepted file, or a review item with a reason |
| 3. [Content extraction](docs/flow/03-content-extraction.md) | [3. Parse](docs/one-pdf-journey.md#stage-3-parse-into-typed-elements) | `./run.sh docs ingest <folder>` | typed blocks with a page and a box |
| 4. [Understanding](docs/flow/04-understanding.md) | [4. Chunk](docs/one-pdf-journey.md#stage-4-chunk-and-write-the-document-graph) | `./run.sh docs ingest <folder>` | one document model, masked chunks, written to Neo4j |
| 6. [Knowledge stores](docs/flow/06-knowledge-stores.md) (vector and keyword index) | [5. Embed](docs/one-pdf-journey.md#stage-5-embed-and-index) | `./run.sh docs index` | a vector and a keyword entry for each chunk |
| 5. [Graph building](docs/flow/05-graph-building.md) | [6. Extract](docs/one-pdf-journey.md#stage-6-extract-entities-and-relations) and [7. Resolve](docs/one-pdf-journey.md#stage-7-resolve-entities) | `./run.sh docs graph build` | the entity graph, merges that can be undone, communities |
| 6. [Knowledge stores](docs/flow/06-knowledge-stores.md) | [8. Load](docs/one-pdf-journey.md#stage-8-load-and-schema-in-neo4j) and [9. Present](docs/one-pdf-journey.md#stage-9-present-and-visualize-the-graph) | what the three commands above left in Neo4j, read in Neo4j Browser | schema, constraints, indexes, counts and the drawn graph |
| 7. [Use and operate](docs/flow/07-use-and-operate.md) | [10. Retrieve](docs/one-pdf-journey.md#stage-10-retrieve) | `./run.sh docs search "<query>"` | ranked chunks |
| 7. [Use and operate](docs/flow/07-use-and-operate.md) | [11. Answer](docs/one-pdf-journey.md#stage-11-answer-with-citations) | `./run.sh docs ask "<question>"` | a cited answer on one rung of the ladder |
| 7. [Use and operate](docs/flow/07-use-and-operate.md) | [12. Evaluate](docs/one-pdf-journey.md#stage-12-evaluate) | `./run.sh docs graph eval`, `docs search-eval`, `docs ask-eval`, `docs quality`, `docs canary`, `docs metrics` | entity, search and answer scores, a canary result and the metrics |
| 7. [Use and operate](docs/flow/07-use-and-operate.md) | [13. Lifecycle](docs/one-pdf-journey.md#stage-13-re-run-update-and-remove) | `./run.sh docs reingest`, `docs delete` | only what changed is rebuilt; a removed document leaves nothing behind |

## The workflow, stage by stage

Each stage is one guide in [docs/flow/](docs/flow/README.md), with one page per box inside it.

### 1. Business sources

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/flow-business-sources-dark.svg">
    <img src="docs/images/flow-business-sources-light.svg" alt="Stage diagram: the mixed PDF and the contract enter as business sources. The boxes are PPT, PDF, DOCX and DOC, Excel, Text, CSV JSON and XML, and HTML and Markdown. The files go on to intake." width="900">
  </picture>
</p>

PPT, PDF, DOCX, DOC, Excel, text, CSV, JSON, XML, HTML and Markdown arrive as they are, each with a reader of its own. Guide: [Business sources](docs/flow/01-business-sources.md).

### 2. Intake

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/flow-intake-dark.svg">
    <img src="docs/images/flow-intake-light.svg" alt="Stage diagram: files to check pass through detect type, malware scan and capture ACL, in that order, and come out as an accepted file or a review item." width="900">
  </picture>
</p>

The front door detects the real type, scans for malware and captures the access rules, so a file is accepted or sent to review before anything reads it. Guide: [Intake](docs/flow/02-intake.md).

### 3. Content extraction

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/flow-content-extraction-dark.svg">
    <img src="docs/images/flow-content-extraction-light.svg" alt="Stage diagram: an accepted file is read into typed blocks. The boxes are text and layout, equations, forms, images, charts, OCR and tables, side by side." width="900">
  </picture>
</p>

Readers turn each accepted file into typed blocks: text with layout, tables, forms, equations, images, charts and OCR for scans. Guide: [Content extraction](docs/flow/03-content-extraction.md).

### 4. Understanding

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/flow-understanding-dark.svg">
    <img src="docs/images/flow-understanding-light.svg" alt="Stage diagram: typed blocks pass through the vision model, become one unified document model, are cut into chunks, and have personal data masked, ending as masked chunks." width="900">
  </picture>
</p>

Blocks become one document model, are cut into chunks that keep their place, and have personal data masked before any index sees the text. Guide: [Understanding](docs/flow/04-understanding.md).

### 5. Graph building

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/flow-graph-building-dark.svg">
    <img src="docs/images/flow-graph-building-light.svg" alt="Stage diagram: masked chunks pass through the ontology, entities and relations, entity resolution and communities and reports, and produce the entity graph." width="900">
  </picture>
</p>

An ontology, entity extraction, five-layer entity resolution and community reports turn the chunks into an entity graph. Guide: [Graph building](docs/flow/05-graph-building.md).

### 6. Knowledge stores

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/flow-knowledge-stores-dark.svg">
    <img src="docs/images/flow-knowledge-stores-light.svg" alt="Stage diagram: chunks and the entity graph are kept in four stores inside one Neo4j database: the knowledge graph, the vector index, provenance and versions, and the keyword index." width="900">
  </picture>
</p>

One Neo4j database holds the knowledge graph, the vector index, the keyword index and the provenance and versions. Guide: [Knowledge stores](docs/flow/06-knowledge-stores.md).

### 7. Use and operate

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/flow-use-and-operate-dark.svg">
    <img src="docs/images/flow-use-and-operate-light.svg" alt="Stage diagram: a question goes through hybrid retrieval, an LLM answer with citations, business users with feedback, and monitoring with re-ingest, ending as a cited answer." width="900">
  </picture>
</p>

Hybrid retrieval and cited answers sit on the ladder of answer, warning, partial answer or no answer, with audit, gaps, metrics and re-ingest to run it. Guide: [Use and operate](docs/flow/07-use-and-operate.md).

## The release workflow around it

The first slice of the project is a smaller workflow with the same idea: a new manual version becomes a candidate,
passes six gates beside the live release, and goes live or stays out. A question is answered only against one pinned
release.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/use-case-dark.svg">
    <img src="docs/images/use-case-light.svg" alt="A question goes to graph facts, manual text, an evidence check and a cited answer, with side exits for an ambiguous name, missing context and nothing found. A new manual becomes a candidate, passes six gates, goes live and can be rolled back." width="900">
  </picture>
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/release-story-dark.svg">
    <img src="docs/images/release-story-light.svg" alt="Release story in four steps. The first release passes all six gates and goes live. A bad build fails the evidence alignment and golden questions gates and is kept out. A fixed build passes and goes live with the new value. A rollback makes the first release live again." width="900">
  </picture>
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/gates-dark.svg">
    <img src="docs/images/gates-light.svg" alt="Six release gates run in order: document coverage, review queue (reports only), graph integrity, evidence alignment, retrieval visibility and golden questions. If every blocking gate passes the release goes live, otherwise it is kept out." width="900">
  </picture>
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/question-flow-dark.svg">
    <img src="docs/images/question-flow-light.svg" alt="How one question is answered. Neo4j pins the active release, matches names, looks up the graph and searches the passage text. The application reads the question, checks that the passage supports the graph fact, and writes a cited answer. A question can stop early with a status: evidence unavailable, unsupported question, unknown or ambiguous name, no extracted assertion, withheld, or needs context." width="900">
  </picture>
</p>

Candidate, gates, switch and rollback are walked through with real output and Neo4j Browser screenshots in
[the walkthrough](docs/walkthrough.md). The document layer, with every rung of the answer ladder, is in
[the document walkthrough](docs/document-walkthrough.md).

## Run it

Needs Docker and [uv](https://docs.astral.sh/uv/). The sample data is in the repository.

```bash
./run.sh check     # lint, format and type checks, no Docker
./run.sh unit      # the unit and docs tests, no Docker
./run.sh up        # start Neo4j in Docker
./run.sh demo      # seed the first release, ask the sample questions, switch and roll back
./run.sh verify    # the whole thing from a clean slate, with saved results
```

Then try the documents: `./run.sh docs ingest`, `./run.sh docs ask "..."`. Every command is in the
[CLI reference](docs/cli.md), every setting in the [configuration reference](docs/configuration.md), and the full
[quick start](docs/reference.md#quick-start) has the prerequisites and the other ways in.

## Every walkthrough and diagram

| To see | Open | Diagrams |
|---|---|---|
| The seven stages with real input and output | [Document flow](docs/flow/README.md) | stage map, one figure per stage and per step |
| One PDF through thirteen stages | [One PDF into a knowledge graph](docs/one-pdf-journey.md) | `docs/images/one-pdf/` |
| The release workflow, step by step | [Walkthrough](docs/walkthrough.md) | `docs/images/walk-*` and `docs/images/walkthrough/` |
| The document layer, every answer rung | [Document walkthrough](docs/document-walkthrough.md) | `docs/images/ingest-flow-*` and `docs/images/document-trace-*` |
| The use case, architecture and results | [The project in depth](docs/overview.md) | graph model, answer statuses, architecture |
| Commands, settings, tests, layout, limits | [Project reference](docs/reference.md) | verify pipeline, test layers, extension points |
| Everything, grouped by what you want to do | [Docs index](docs/README.md) | all of the above |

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
