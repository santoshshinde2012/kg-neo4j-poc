# Documentation index

Start with [the walkthrough](walkthrough.md): it runs the whole proof of concept step by step. Everything else is a
reference you can open when you need it.

## Start here

| Page | Read it to |
|---|---|
| [Walkthrough](walkthrough.md) | run the first slice end to end: ingest, gates, release, questions, rollback |
| [Document walkthrough](document-walkthrough.md) | run the document layer on a mixed PDF and a contract, with every answer-ladder rung |
| [Flow guides](flow/README.md) | follow one sample through the seven stages: one guide per stage and one per box (33 step guides) |
| [One PDF into a knowledge graph](one-pdf-journey.md) | follow ONE PDF with every content type (headings, tables, figures, scans, equations and more) through thirteen stages, from file to graph, search, a cited answer, checks and removal |
| [Running it](running.md) | install, start, stop and reset the local setup |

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

## Project files

[README](../README.md), [CHANGELOG](../CHANGELOG.md), [CONTRIBUTING](../CONTRIBUTING.md) and
[SECURITY](../SECURITY.md) are in the repository root.
