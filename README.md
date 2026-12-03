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
<img alt="Tests: 1622 unit and 54 integration passing" src="https://img.shields.io/badge/tests-1622_unit_%2B_54_integration-2EA44F?style=flat-square">
<img alt="Coverage: 95 percent" src="https://img.shields.io/badge/coverage-95%25-2EA44F?style=flat-square">
<a href="https://docs.astral.sh/ruff/"><img alt="Code style: ruff" src="https://img.shields.io/badge/code_style-ruff-261230?style=flat-square&logo=ruff&logoColor=D7FF64"></a>
<img alt="Types: mypy strict" src="https://img.shields.io/badge/types-mypy_strict-2A6DB2?style=flat-square">
</p>

<p>
<a href="#run-it">Run it</a> ·
<a href="#the-workflow-at-a-glance">Workflow</a> ·
<a href="#the-workflow-stage-by-stage">Stages</a> ·
<a href="#the-release-workflow-around-it">Release</a> ·
<a href="#every-walkthrough-and-diagram">Walkthroughs and diagrams</a> ·
<a href="docs/README.md">Docs index</a> ·
<a href="docs/research/knowledge-graph-challenges.md">Research</a> ·
<a href="CONTRIBUTING.md">Contributing</a>
</p>

</div>

Read the articles:

- [From Business Documents to Cited Answers with Neo4j](https://medium.com/@santosh-shinde/from-business-documents-to-cited-answers-with-neo4j-9836b0273ee3?sk=574443c7f6a7ebbbabdac28da0d38782)
- [How Files Become a Knowledge Graph](https://medium.com/gitconnected/how-files-become-a-knowledge-graph-4766e2305418)

> [!NOTE]
> **Made-up data only.** Every appliance, model number, manual and setting here is invented ("Home Oven 600",
> "Compact Oven 450", "Air Fryer 300"). No real brand or product is used, and nothing here is cooking advice.

## What it does

Teams keep their knowledge in PDFs, Word files, sheets and slides, and a question about it often needs facts from more
than one file. A plain search finds words, not answers; a chat model can mix up versions, show a passage to someone who
should not see it, or say something no source says. This project tries one careful way to handle that on a laptop.

Files of many types go in; a question gets a cited answer, or an honest "could not answer". A Neo4j graph says what is
connected, document passages say what the sources state, and an answer is shown only when its passage supports it.
Every question reads only the documents its asker may see. New content becomes a numbered release that is checked
beside the live one, switched on in one step and rolled back in one step. Everything runs on a laptop and needs no API
keys.

## Run it

Needs Docker with Compose, [uv](https://docs.astral.sh/uv/) and bash, and the free local ports 17474 and 17687. uv
installs Python 3.12 and the locked dependencies. The sample data is in the repository; the
[prerequisites](docs/reference.md#prerequisites) list the tested versions.

```bash
./run.sh check     # lint, format and type checks, no Docker
./run.sh unit      # the unit and docs tests, no Docker
./run.sh up        # start Neo4j in Docker
./run.sh demo      # seed the first release, ask the sample questions, switch and roll back
./run.sh verify    # the whole thing from a clean slate, with saved results
```

Then try the documents with the one-PDF sample. Without a sign-in you state who is asking; every question reads only the
documents its access rules allow ([protection](docs/protection.md)):

```bash
export KG_USER=analyst KG_GROUPS=procurement,legal,risk,finance
./run.sh docs ingest examples/one-pdf/input   # read, chunk, mask and store one PDF
./run.sh docs index                           # the keyword and vector indexes
./run.sh docs graph build                     # entities, facts and communities
./run.sh docs ask "Who supplies Sensor-Y?"   # Orion Ltd, cited to Vendor Review 1, page 3
```

Sign-in is optional and runs in Docker Compose too: `./run.sh auth init` (random secrets in `.env`) and
`./run.sh auth up` start Keycloak with the demo realm, `./run.sh auth login` signs you in, and `./run.sh api` serves
the same questions over HTTP to callers with a Keycloak access token ([sign-in](docs/sign-in.md)).

The other extras are off by default too: local models, the HHEM judge, tracing to Jaeger, `GET /metrics`, TLS for
Bolt and the API, and a vision model for scanned pages. The [project reference](docs/reference.md#prerequisites) lists
how to turn each one on, and [troubleshooting](docs/troubleshooting.md) covers what goes wrong with them.

### The whole use case, signed in

One PDF from the file to a permission-scoped, cited answer, then a group change, a rights change and the audit trail.
The sample `examples/one-pdf/input/vendor-review.pdf` is labeled for the groups `risk` and `procurement`; the demo
realm has `santosh` (`/procurement`), `ravi` (`/risk`), `leo` (`/legal`) and `dana` (`/finance/ap`).

```bash
./run.sh up && ./run.sh auth init && ./run.sh auth up
./run.sh docs ingest examples/one-pdf/input   # scan, read, chunk, mask, store, with the source's access rules
./run.sh docs index                           # the keyword and vector indexes
./run.sh docs graph build                     # entities, facts and communities in Neo4j
./run.sh auth login                           # approve the code in the browser, for example as santosh
./run.sh docs ask "What does the vendor risk review cover?"   # an answer cited to Vendor Review page 1
./run.sh auth logout && ./run.sh auth login   # now as leo: the same question finds nothing, and says nothing about why
./run.sh docs acl-refresh examples/one-pdf/input --dry-run   # after the source adds or removes a group
./run.sh docs audit --action access_denied    # who was refused what, by id only
```

A removal from a group in Keycloak applies when the token expires (300 seconds in the demo realm), or on the next request
with `KG_MEMBERSHIP=live`. The [sign-in walkthrough](docs/sign-in-walkthrough.md) runs all of it with real output, four
users at once through the HTTP API.

Better search and name masking are optional: `./run.sh models` installs a small embedding model, a cross-encoder re-ranker and
a spaCy name model (about 1 GB of libraries and 190 MB of model files, once, pinned in `uv.lock` and to model commits).
Until you run it the hashing and word-overlap fallbacks are used; `KG_MODELS=offline` forces them (the saved guides were
captured that way). Every command is in the
[CLI reference](docs/cli.md), every setting in the [configuration reference](docs/configuration.md), and the full
[quick start](docs/reference.md#quick-start) has the prerequisites and the other ways in.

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

And this is the graph that one PDF leaves in Neo4j, as Neo4j Browser draws it: the document, its sections and chunks, the
table and the figure, the mentions, the entities and the facts between them, and the communities. Every stage below shows
the part of it that the stage inserts, with the Cypher query that draws it and a count of what is drawn; the
[views guide](docs/graph-views.md) has the steps to open each one yourself.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/one-pdf/one-pdf-whole-graph-dark.png">
    <img src="docs/images/one-pdf/one-pdf-whole-graph-light.png" alt="Neo4j Browser graph of everything the one PDF put in the database. A blue document node leads to gray section nodes, then to yellow chunk nodes, a green table node and a pink figure node. Chunks lead to small gray mention nodes, which resolve to purple entity nodes such as Orion Ltd, ABC Ltd and Sensor-Y, and two red community nodes gather the entities." width="900">
  </picture>
</p>

The same sample goes through every stage in the [document flow](docs/flow/README.md), with the real input, command and
output of each step. [One PDF into a knowledge graph](docs/one-pdf-journey.md) follows a single file through all thirteen
steps. The [stage checklist](docs/stage-checklist.md) maps every box to its code, command and test, and [design steps and the POC stages](docs/design-mapping.md) maps the seven steps of the production design to them.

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

<!-- stage:begin -->
- **In:** The PPT, PDF, DOCX and DOC, Excel, text, CSV, JSON, XML, HTML and Markdown files of a folder.
- **Out:** Files with a format and a reader chosen, ready for intake.
- **Command:** `./run.sh docs ingest <folder>`
- **Real input and output:** [the Business sources guide](docs/flow/01-business-sources.md) and its step guides.
- **In Neo4j:** Not applicable: Stage 1 only reads files, so it has no picture of the graph.
- **Limits:** A legacy `.xls` or `.ppt` needs LibreOffice, which is not installed here, so that path is tested with a fake runner only. More in [the guide](docs/flow/01-business-sources.md#limits).
- Previous: [the workflow at a glance](#the-workflow-at-a-glance). Next: [Intake](#2-intake).
<!-- stage:end -->

### 2. Intake

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/flow-intake-dark.svg">
    <img src="docs/images/flow-intake-light.svg" alt="Stage diagram: files to check pass through detect type, malware scan and capture ACL, in that order, and come out as an accepted file or a review item." width="900">
  </picture>
</p>

The front door detects the real type, scans for malware and captures the access rules, so a file is accepted or sent to review before anything reads it. Every question later reads only the documents those rules allow for the person asking, and an unlabeled document or a question with no requester reads nothing. Guide: [Intake](docs/flow/02-intake.md).

<!-- stage:begin -->
- **In:** The files of the folder.
- **Out:** An accepted file with its hash, true type and access rules, or a review item with a reason.
- **Command:** `./run.sh docs ingest <folder>`
- **Real input and output:** [the Intake guide](docs/flow/02-intake.md) and its step guides.
- **In Neo4j:** Not applicable: Stage 2 checks the file before it is read, so it has no picture of the graph.
- **Limits:** Without ClamAV only local signatures are checked; install ClamAV for a real scan. More in [the guide](docs/flow/02-intake.md#limits).
- Previous: [Business sources](#1-business-sources). Next: [Content extraction](#3-content-extraction).
<!-- stage:end -->

### 3. Content extraction

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/flow-content-extraction-dark.svg">
    <img src="docs/images/flow-content-extraction-light.svg" alt="Stage diagram: an accepted file is read into typed blocks. The boxes are text and layout, equations, forms, images, charts, OCR and tables, side by side." width="900">
  </picture>
</p>

Readers turn each accepted file into typed blocks: text with layout, tables, forms, equations, images, charts and OCR for scans. Guide: [Content extraction](docs/flow/03-content-extraction.md).

<!-- stage:begin -->
- **In:** The accepted files.
- **Out:** Typed blocks (text, tables, figures, equations, forms and OCR text), each with a page and a box.
- **Command:** `./run.sh docs ingest <folder>`
- **Real input and output:** [the Content extraction guide](docs/flow/03-content-extraction.md) and its step guides.
- **In Neo4j:** Not applicable: Stage 3 works in memory before the write, so it has no picture of the graph.
- **Limits:** OCR quality depends on the engine and the scan; low-confidence lines are flagged, not corrected. More in [the guide](docs/flow/03-content-extraction.md#limits).
- Previous: [Intake](#2-intake). Next: [Understanding](#4-understanding).
<!-- stage:end -->

### 4. Understanding

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/flow-understanding-dark.svg">
    <img src="docs/images/flow-understanding-light.svg" alt="Stage diagram: typed blocks pass through the vision model, become one unified document model, are cut into chunks, and have personal data masked, ending as masked chunks." width="900">
  </picture>
</p>

Blocks become one document model, are cut into chunks that keep their place, and have personal data masked before any index sees the text. Guide: [Understanding](docs/flow/04-understanding.md).

<!-- stage:begin -->
- **In:** The typed blocks.
- **Out:** One document model and masked chunks, written to Neo4j with their where-am-I lines.
- **Command:** `./run.sh docs ingest <folder>`
- **Real input and output:** [the Understanding guide](docs/flow/04-understanding.md) and its step guides.
- **In Neo4j:** The unified document model as stored: each document, its sections, and the chunks, tables and figures on them. Query `examples/flow/queries/view-lexical.cypher`; counted from it, the picture draws 27 nodes and 25 relationships.
- **Limits:** Offline, masking is pattern-based: it finds emails, phones and ids, not names; the spaCy model of `./run.sh models` adds names. More in [the guide](docs/flow/04-understanding.md#limits).
- Previous: [Content extraction](#3-content-extraction). Next: [Graph building](#5-graph-building).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/flow/flow-lexical-graph-dark.png">
    <img src="docs/images/flow/flow-lexical-graph-light.png" alt="Neo4j Browser graph. Two blue document nodes, each joined to gray section nodes, which are joined to yellow chunk nodes, green table nodes and pink figure nodes." width="760">
  </picture>
</p>
<!-- stage:end -->

### 5. Graph building

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/flow-graph-building-dark.svg">
    <img src="docs/images/flow-graph-building-light.svg" alt="Stage diagram: masked chunks pass through the ontology, entities and relations, entity resolution and communities and reports, and produce the entity graph." width="900">
  </picture>
</p>

An ontology, entity extraction, five-layer entity resolution and Leiden community reports (Neo4j Graph Data Science) turn the chunks into an entity graph. Guide: [Graph building](docs/flow/05-graph-building.md).

<!-- stage:begin -->
- **In:** The chunks in Neo4j.
- **Out:** Entities and relations with their evidence, merges that can be undone, and communities.
- **Command:** `./run.sh docs graph build`
- **Real input and output:** [the Graph building guide](docs/flow/05-graph-building.md) and its step guides.
- **In Neo4j:** The facts between entities: who is party to what, what supplies what, what carries which clause or obligation. Query `examples/flow/queries/view-entity-graph.cypher`; counted from it, the picture draws 15 nodes and 13 relationships.
- **Limits:** The rule-based extractor is narrow; the checker keeps it honest but cannot make it find more. More in [the guide](docs/flow/05-graph-building.md#limits).
- Previous: [Understanding](#4-understanding). Next: [Knowledge stores](#6-knowledge-stores).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/flow/flow-entity-graph-dark.png">
    <img src="docs/images/flow/flow-entity-graph-light.png" alt="Neo4j Browser graph of purple entity nodes joined by arrows named after the relation, such as PARTY_TO, SUPPLIES and HAS_OBLIGATION." width="760">
  </picture>
</p>
<!-- stage:end -->

### 6. Knowledge stores

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/flow-knowledge-stores-dark.svg">
    <img src="docs/images/flow-knowledge-stores-light.svg" alt="Stage diagram: chunks and the entity graph are kept in four stores inside one Neo4j database: the knowledge graph, the vector index, provenance and versions, and the keyword index." width="900">
  </picture>
</p>

One Neo4j database holds the knowledge graph, the vector index, the keyword index and the provenance and versions. Guide: [Knowledge stores](docs/flow/06-knowledge-stores.md).

<!-- stage:begin -->
- **In:** The chunks and the entity graph.
- **Out:** The stored graph, a vector index, a keyword index and the provenance of every chunk.
- **Command:** `./run.sh docs index`
- **Real input and output:** [the Knowledge stores guide](docs/flow/06-knowledge-stores.md) and its step guides.
- **In Neo4j:** The whole stored graph at once: documents, sections, chunks, mentions, entities, facts and the community. Query `examples/flow/queries/view-knowledge-graph.cypher`; counted from it, the picture draws 75 nodes and 99 relationships.
- **Limits:** Neo4j Community has no read-only database user, so read-only is enforced per query by the code. More in [the guide](docs/flow/06-knowledge-stores.md#limits).
- Previous: [Graph building](#5-graph-building). Next: [Use and operate](#7-use-and-operate).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/flow/flow-knowledge-graph-dark.png">
    <img src="docs/images/flow/flow-knowledge-graph-light.png" alt="Neo4j Browser graph of everything stored. Blue document nodes, gray sections, yellow chunks, small gray mentions, purple entities and a red community node, joined by their relationships." width="760">
  </picture>
</p>
<!-- stage:end -->

### 7. Use and operate

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/flow-use-and-operate-dark.svg">
    <img src="docs/images/flow-use-and-operate-light.svg" alt="Stage diagram: a question goes through hybrid retrieval, an LLM answer with citations, business users with feedback, and monitoring with re-ingest, ending as a cited answer." width="900">
  </picture>
</p>

Hybrid retrieval and cited answers sit on the ladder of answer, warning, partial answer or no answer, with audit, gaps, metrics and re-ingest to run it. Guide: [Use and operate](docs/flow/07-use-and-operate.md).

<!-- stage:begin -->
- **In:** A question, or a file that changed.
- **Out:** A checked answer with its citations, or only what changed rebuilt.
- **Command:** `./run.sh docs ask "<question>"`
- **Real input and output:** [the Use and operate guide](docs/flow/07-use-and-operate.md) and its step guides.
- **In Neo4j:** The place an answer cites: the document version, the section Spend by vendor, and the chunk and table in it. Query `examples/flow/queries/view-citation.cypher`; counted from it, the picture draws 5 nodes and 4 relationships.
- **Limits:** Router and writer are rule-based by default; a language model would handle more phrasings, and is tested with fake posts only. More in [the guide](docs/flow/07-use-and-operate.md#limits).
- Previous: [Knowledge stores](#6-knowledge-stores). Next: [the release workflow around it](#the-release-workflow-around-it).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/flow/flow-citation-dark.png">
    <img src="docs/images/flow/flow-citation-light.png" alt="Neo4j Browser graph. A blue document node leads to the gray section node Spend by vendor, which leads to a yellow chunk node and a green table node." width="760">
  </picture>
</p>
<!-- stage:end -->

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

<!-- release:begin -->
- **In:** A new manual version: a folder with the catalog, the vocabulary, the golden questions and the manual.
- **Out:** A release that is live, or a candidate that stays out, with the result of each of the six gates.
- **Command:** `./run.sh seed examples/walkthrough/toaster-v1`
- **Real input and output:** [the walkthrough](docs/walkthrough.md), steps 5 to 10.
- **In Neo4j:** The graph of release R0001: the appliance, its feature, food and mode, the manual and two instructions. Query `examples/walkthrough/queries/view-full-graph.cypher`; counted from it, the picture draws 7 nodes and 10 relationships.
- **Limits:** The gates check the sample's contract and golden questions only, and the review queue gate reports without blocking. More in [the walkthrough](docs/walkthrough.md#13-what-this-shows).
- Previous: [Use and operate](#7-use-and-operate). Next: [Every walkthrough and diagram](#every-walkthrough-and-diagram).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/walkthrough/browser-full-graph-dark.png">
    <img src="docs/images/walkthrough/browser-full-graph-light.png" alt="Neo4j Browser showing the sample graph for release R0001 with its seven connected nodes. Two green use instruction nodes, Wire rack 200 and Crumb tray 190, connect to the blue Toaster Oven 100 appliance, the orange Bagel food, the purple Toast mode and the gray manual node, and the appliance links to a pink timer feature and the manual, with a relationship line for each link." width="760">
  </picture>
</p>
<!-- release:end -->

## Every walkthrough and diagram

| To see | Open | Diagrams |
|---|---|---|
| The seven stages with real input and output | [Document flow](docs/flow/README.md) | stage map, one figure per stage and per step |
| One PDF through thirteen stages | [One PDF into a knowledge graph](docs/one-pdf-journey.md) | `docs/images/one-pdf/` |
| The release workflow, step by step | [Walkthrough](docs/walkthrough.md) | `docs/images/walk-*` and `docs/images/walkthrough/` |
| The document layer, every answer rung | [Document walkthrough](docs/document-walkthrough.md) | `docs/images/ingest-flow-*` and `docs/images/document-trace-*` |
| Sign-in, four users, group and rights changes, the audit trail | [Sign-in walkthrough](docs/sign-in-walkthrough.md) | `docs/images/sign-in/` |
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
