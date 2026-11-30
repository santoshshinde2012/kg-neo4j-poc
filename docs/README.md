# Documentation index

This index is a map of the workflow. A file goes in at the left of the stage map and a cited answer comes out at the
right; each stage below has a guide with real input and output, a diagram, and the pages that explain how it works.
Start at [the README](../README.md) for the short tour, or at the stage you care about.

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

## The walkthroughs, and what each is for

There are four walkthroughs. They overlap on purpose in the sample they use, and differ in what they follow.

| Walkthrough | Follows | Open it to | Diagrams |
|---|---|---|---|
| [Document flow](flow/README.md) | one sample through the **seven stages** | see what each stage and box does, with its input, command and output | `images/flow-*`, `images/step-*` |
| [One PDF into a knowledge graph](one-pdf-journey.md) | **one PDF** with every content type through **thirteen steps** | watch a single file become a graph, a cited answer and a removal | `images/one-pdf/` (journey, one per step, graph and index screenshots) |
| [Walkthrough](walkthrough.md) | the **release workflow** of the first slice | run ingest, six gates, switch, questions and rollback with Neo4j Browser | `images/walk-*`, `images/walkthrough-*`, `images/ingest-flow-*`, `images/document-trace-*`, `images/extraction-*`, `images/walkthrough/` |
| [Document walkthrough](document-walkthrough.md) | the **document layer** on a mixed PDF and a contract | see all four rungs of the answer ladder with real output | `images/approach-*` and the terminal captures it shows |

## Set up and run

| Page | Read it to |
|---|---|
| [Running it](running.md) | install, start, stop and reset the local setup |
| [Project reference](reference.md) | quick start, commands, configuration, tests, layout, limits and clean-up in one place |
| [The project in depth](overview.md) | the use case, why a graph and documents together, the architecture and the saved results |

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
| [Protection](protection.md) | malware scan, access rules as metadata, personal-data masking, prompt-injection screen |
| [Entity graph](entity-graph.md) | ontology, extraction, five-layer entity resolution, review |
| [Search](search.md) | chunks, the vector and keyword indexes, rank fusion, re-ranking, valid dates |
| [Answers](answers.md) | the router, text-to-Cypher, the answer ladder, conflicts |
| [Communities](communities.md) | communities and reports for whole-collection questions |
| [Production readiness](production-readiness.md) | what is production-grade today, what a deployment would swap, and a checklist with honest statuses |
| [Operations](operations.md) | audit, gaps, feedback, metrics, canary, deletion, re-ingest |
| [Design notes](design-notes.md) | the choices behind the design, and what is left out |
| [Use case](use-case.md) | the problem the project solves |

## Plan and cost

| Page | Covers |
|---|---|
| [Rollout](rollout.md) | phases, gates and the register of open decisions |
| [Infrastructure](infrastructure.md) | sizing, scaling, cost and security mapping |
| [Stage checklist](stage-checklist.md) | every box of the seven stages with its code, command and test |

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
| Terminal captures and screenshots | `images/ask-output.svg`, `images/test-summary.svg`, `images/walkthrough/`, `images/flow/`, `images/neo4j-browser.png` | [reference](reference.md), [walkthrough](walkthrough.md) |

## Project files

[README](../README.md), [CHANGELOG](../CHANGELOG.md), [CONTRIBUTING](../CONTRIBUTING.md) and
[SECURITY](../SECURITY.md) are in the repository root.
