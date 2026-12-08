# Documentation index

This index is a map of the workflow. A file goes in at the left of the stage map and a cited answer comes out at the
right; each stage below has a guide with real input and output, a diagram, and the pages that explain how it works.
Start at [the README](../README.md) for the short tour, or at the stage you care about.
Altogether there are 93 workflow sections: the seven README stages, this index, the seven stage guides and 33 step
guides in the document flow, the 13 one-PDF stages, the 11 steps of the [release walkthrough](walkthrough.md), the nine
steps of the [document walkthrough](document-walkthrough.md), the ten steps of the
[sign-in walkthrough](sign-in-walkthrough.md), the release section of the README and the
[stage checklist](stage-checklist.md).

## Start here

| Page | Read it to |
|---|---|
| [Use case](use-case.md) | see the problem the project solves, and for whom |
| [The project in depth](overview.md) | see why a graph and documents together, the architecture and the saved results |
| [Project reference](reference.md#quick-start) | install it, run it and find any command, setting or test |

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/stage-map-dark.svg">
    <img src="images/stage-map-light.svg" alt="The seven stages of the architecture, left to right: business sources, intake, content extraction, understanding, graph building, knowledge stores, and use and operate, with every box in each stage." width="900">
  </picture>
</p>

## The workflow, stage by stage

| # | Stage | Guide (with its diagrams) | How it works | Stage diagram |
|---|---|---|---|---|
| 1 | Business sources | [Business sources](flow/01-business-sources.md) | [Document types](document-types.md) | `images/flow-business-sources-*` |
| 2 | Intake | [Intake](flow/02-intake.md) | [Protection](protection.md) | `images/flow-intake-*` |
| 3 | Content extraction | [Content extraction](flow/03-content-extraction.md) | [Document types](document-types.md) | `images/flow-content-extraction-*` |
| 4 | Understanding | [Understanding](flow/04-understanding.md) | [Search](search.md), [Protection](protection.md) | `images/flow-understanding-*` |
| 5 | Graph building | [Graph building](flow/05-graph-building.md) | [Entity graph](entity-graph.md), [Communities](communities.md) | `images/flow-graph-building-*` |
| 6 | Knowledge stores | [Knowledge stores](flow/06-knowledge-stores.md) | [Search](search.md), [Code structure](architecture.md) | `images/flow-knowledge-stores-*` |
| 7 | Use and operate | [Use and operate](flow/07-use-and-operate.md) | [Answers](answers.md), [Operations](operations.md) | `images/flow-use-and-operate-*` |

All seven are listed with their 33 box guides in [the document flow](flow/README.md); every box has its own diagram
(`images/step-<stage>-<box>-*`). [The stage checklist](stage-checklist.md) maps every box to its code, command and test.

## The inserted graph in Neo4j Browser

Each stage that writes to Neo4j or reads from it shows a picture of the graph, its Cypher query and a count of what is
drawn. [The views guide](graph-views.md) lists all of them and has the steps to open each one in Neo4j Browser.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/one-pdf/one-pdf-whole-graph-dark.png">
    <img src="images/one-pdf/one-pdf-whole-graph-light.png" alt="Neo4j Browser graph of everything the one PDF put in the database. A blue document node leads to gray section nodes, then to yellow chunk nodes, a green table node and a pink figure node. Chunks lead to small gray mention nodes, which resolve to purple entity nodes such as Orion Ltd, ABC Ltd and Sensor-Y, and two red community nodes gather the entities." width="900">
  </picture>
</p>

| Stage | Neo4j Browser view |
|---|---|
| 1. Business sources | not applicable: files are only read |
| 2. Intake | not applicable: the file is checked before it is read |
| 3. Content extraction | not applicable: it works in memory before the write |
| 4. Understanding | [the unified document model and the chunks](flow/04-understanding.md#in-the-graph) |
| 5. Graph building | [the schema, the entity graph, the merges and the communities](flow/05-graph-building.md#in-the-graph) |
| 6. Knowledge stores | [the whole graph, the vector and keyword hits and the provenance](flow/06-knowledge-stores.md#in-the-graph) |
| 7. Use and operate | [the hybrid hits, the citation path and the document versions](flow/07-use-and-operate.md#in-the-graph) |

## How the seven stages and the thirteen steps map to each other

The document flow describes the architecture in seven stages; the one-PDF page follows one file in thirteen. This table is the key between them.

| Document flow (7 stages) | One PDF (13 stages) | Command that does it | What comes out |
|---|---|---|---|
| 1. [Business sources](flow/01-business-sources.md) | [1. Input](one-pdf-journey.md#stage-1-the-input-pdf-and-its-content-types) | the files and `manifest.json` in a folder | files to check |
| 2. [Intake](flow/02-intake.md) | [2. Scan](one-pdf-journey.md#stage-2-scan-and-intake) | `./run.sh docs ingest <folder>` | an accepted file, or a review item with a reason |
| 3. [Content extraction](flow/03-content-extraction.md) | [3. Parse](one-pdf-journey.md#stage-3-parse-into-typed-elements) | `./run.sh docs ingest <folder>` | typed blocks with a page and a box |
| 4. [Understanding](flow/04-understanding.md) | [4. Chunk](one-pdf-journey.md#stage-4-chunk-and-write-the-document-graph) | `./run.sh docs ingest <folder>` | one document model, masked chunks, written to Neo4j |
| 6. [Knowledge stores](flow/06-knowledge-stores.md) (vector and keyword index) | [5. Embed](one-pdf-journey.md#stage-5-embed-and-index) | `./run.sh docs index` | a vector and a keyword entry for each chunk |
| 5. [Graph building](flow/05-graph-building.md) | [6. Extract](one-pdf-journey.md#stage-6-extract-entities-and-relations) and [7. Resolve](one-pdf-journey.md#stage-7-resolve-entities) | `./run.sh docs graph build` | the entity graph, merges that can be undone, communities |
| 6. [Knowledge stores](flow/06-knowledge-stores.md) | [8. Load](one-pdf-journey.md#stage-8-load-and-schema-in-neo4j) and [9. Present](one-pdf-journey.md#stage-9-present-and-visualize-the-graph) | what the three commands above left in Neo4j, read in Neo4j Browser | schema, constraints, indexes, counts and the drawn graph |
| 7. [Use and operate](flow/07-use-and-operate.md) | [10. Retrieve](one-pdf-journey.md#stage-10-retrieve) | `./run.sh docs search "<query>"` | ranked chunks |
| 7. [Use and operate](flow/07-use-and-operate.md) | [11. Answer](one-pdf-journey.md#stage-11-answer-with-citations) | `./run.sh docs ask "<question>"` | a cited answer on one rung of the ladder |
| 7. [Use and operate](flow/07-use-and-operate.md) | [12. Evaluate](one-pdf-journey.md#stage-12-evaluate) | `./run.sh docs graph eval`, `docs search-eval`, `docs ask-eval`, `docs quality`, `docs canary`, `docs metrics` | entity, search and answer scores, a canary result and the metrics |
| 7. [Use and operate](flow/07-use-and-operate.md) | [13. Lifecycle](one-pdf-journey.md#stage-13-re-run-update-and-remove) | `./run.sh docs reingest`, `docs delete` | only what changed is rebuilt; a removed document leaves nothing behind |

## The walkthroughs, and what each is for

There are five walkthroughs. They overlap on purpose in the sample they use, and differ in what they follow.

| Walkthrough | Follows | Open it to | Diagrams |
|---|---|---|---|
| [Document flow](flow/README.md) | one sample through the **seven stages** | see what each stage and box does, with its input, command and output | `images/flow-*`, `images/step-*` |
| [One PDF into a knowledge graph](one-pdf-journey.md) | **one PDF** with every content type through **thirteen steps** | watch a single file become a graph, a cited answer and a removal | `images/one-pdf/` (journey, one per step, graph and index screenshots) |
| [Walkthrough](walkthrough.md) | the **release workflow** of the first slice | run ingest, six gates, switch, questions and rollback with Neo4j Browser | `images/walk-*`, `images/walkthrough-*`, `images/ingest-flow-*`, `images/document-trace-*`, `images/extraction-*`, `images/walkthrough/` |
| [Document walkthrough](document-walkthrough.md) | the **document layer** on a mixed PDF and a contract | see all four rungs of the answer ladder with real output | `images/approach-*` and the terminal captures it shows |
| [Sign-in walkthrough](sign-in-walkthrough.md) | **four signed-in users** asking about one PDF | see who gets an answer, a removal mid-session, a rights change at the source and the audit trail | `images/sign-in/` |

## Set up and run

| Page | Read it to |
|---|---|
| [Project reference](reference.md) | quick start, commands, configuration, tests, layout, limits and clean-up in one place |
| [Running it](running.md) | audit, gaps, feedback, metrics, canaries, regressions, deletes and re-ingest on the document corpus |
| [Sign-in](sign-in.md) | Keycloak through Docker Compose profiles (dev, production-like on PostgreSQL, a throwaway test server), the realm, its clients and its secrets |
| [Operations](operations.md) | settings and secrets, logs, health, exit status, backup and restore, upgrades, container hardening and the weekly routine |
| [Production readiness](production-readiness.md) | what is production-grade today, what a deployment would swap, a checklist with honest statuses and the best-practice audit |

## Reference

| Page | Read it to |
|---|---|
| [CLI reference](cli.md) | find every command and option |
| [Configuration reference](configuration.md) | find every environment variable, default and accepted value |
| [Troubleshooting](troubleshooting.md) | fix an error message or a held file |
| [Glossary](glossary.md) | look up a term used in the docs and the code |
| [Code structure](architecture.md) | see which package implements which stage |
| [Document types](document-types.md) | see which file types are read, and how |

## How each part works

| Page | Covers |
|---|---|
| [Protection](protection.md) | malware scan, access rules enforced on every question, personal-data masking, prompt-injection screen, the red-team set |
| [Entity graph](entity-graph.md) | ontology, extraction, five-layer entity resolution, review |
| [Ontology migration](ontology-migration.md) | changing the ontology of a live graph: expand, batched backfill, dual read, golden proof, pointer rollback, contract |
| [Search](search.md) | chunks, the vector and keyword indexes, rank fusion, re-ranking, valid dates |
| [Answers](answers.md) | the router, text-to-Cypher, the answer ladder, conflicts |
| [Communities](communities.md) | communities and reports for whole-collection questions |
| [Design notes](design-notes.md) | the choices behind the design, and what is left out |
| [Knowledge graph challenges](research/knowledge-graph-challenges.md) | the current challenges of a Neo4j knowledge graph, best practice with sources, and how this POC covers each |

## Plan and cost

| Page | Covers |
|---|---|
| [Rollout](rollout.md) | phases, gates and the register of open decisions |
| [Infrastructure](infrastructure.md) | sizing, scaling, cost and security mapping |
| [Stage checklist](stage-checklist.md) | every box of the seven stages with its code, command and test |
| [Design steps and the POC stages](design-mapping.md) | the seven steps of the production design mapped to the POC stages, with what is partial or out of scope |

## Every diagram

Every diagram is a light and a dark SVG with a 2x PNG next to it, shown through `<picture>` so it follows the reader's
theme. They are generated by [scripts/render_diagrams.py](../scripts/render_diagrams.py) and checked by the docs tests.

| Diagram family | Folder and names | Shown in |
|---|---|---|
| Approach, stage map, architecture | `images/approach-*`, `images/stage-map-*`, `images/architecture-*` | [README](../README.md), [document walkthrough](document-walkthrough.md), [overview](overview.md) |
| Stage and box diagrams | `images/flow-<stage>-*`, `images/step-<stage>-<box>-*` | [flow guides](flow/README.md) |
| One PDF, thirteen steps | `images/one-pdf/one-pdf-*` | [one PDF journey](one-pdf-journey.md) |
| Release story, gates, lifecycle, storage | `images/release-*`, `images/gates-*`, `images/use-case-*` | [README](../README.md), [overview](overview.md), [walkthrough](walkthrough.md), [use case](use-case.md) |
| Walkthrough steps | `images/walk-*`, `images/walkthrough-*` | [walkthrough](walkthrough.md) |
| Document layer | `images/ingest-flow-*`, `images/ingest-pipeline-*`, `images/document-trace-*`, `images/extraction-*`, `images/question-*` | [walkthrough](walkthrough.md), [design notes](design-notes.md), [use case](use-case.md) |
| Graph model and data | `images/graph-model-*`, `images/property-graph-*`, `images/sample-*`, `images/neo4j-roles-*` | [overview](overview.md), [use case](use-case.md), [walkthrough](walkthrough.md) |
| Tests, config and operations | `images/test-layers-*`, `images/verify-pipeline-*`, `images/config-precedence-*`, `images/backup-restore-*`, `images/health-checks-*`, `images/connection-retries-*`, `images/container-limits-*`, `images/cleanup-states-*`, `images/upgrade-path-*`, `images/production-gap-*`, `images/extension-points-*` | [reference](reference.md), [operations](operations.md) |
| Terminal captures and screenshots | `images/ask-output.svg`, `images/test-summary.svg`, `images/walkthrough/`, `images/flow/` | [reference](reference.md), [walkthrough](walkthrough.md) |

## Project files

[README](../README.md), [CHANGELOG](../CHANGELOG.md), [CONTRIBUTING](../CONTRIBUTING.md),
[CODE_OF_CONDUCT](../CODE_OF_CONDUCT.md) and [SECURITY](../SECURITY.md) are in the repository root.
