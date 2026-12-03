# Code structure: which package does which stage

The code is organized the way the data flows. This page shows the seven stages of the architecture, the package that
implements each one, and how the packages depend on each other. The rule that keeps it tidy is checked by a test: the
core never imports an adapter, and only the composition root and the `wiring/` modules name a concrete adapter. The
document-intelligence core also opens no network connection and starts no child process: the Ollama clients, ClamAV,
Tesseract, Apple Vision, the legacy-Office converters and the process guard live in `adapters/docint/`.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/stage-map-dark.svg">
    <img src="images/stage-map-light.svg" alt="The seven stages of the architecture, left to right: business sources, intake, content extraction, understanding, graph building, knowledge stores, and use and operate, with every box in each stage." width="900">
  </picture>
</p>

## Stage to package

All paths are under `src/kg_poc/`.

| Stage | Package or module | What it holds |
|---|---|---|
| 1 Business sources | `docint/corpus.py`, `docint/archive.py` | the corpus entry and manifest, ZIP expansion |
| 2 Intake | `docint/frontdoor/`, `docint/acl.py`, `docint/records.py` | type detection, size, password, macro and malware checks, access rules, the document record |
| 3 Content extraction | `docint/readers/`, `docint/pdf/`, `docint/ocr/`, `docint/charts/`, `docint/pictures.py`, `docint/registry.py`, `adapters/docint/process_guard.py` | one reader per file type, PDF text, tables and forms, OCR engines, chart interpreters, the guard that reads under a time limit |
| 4 Understanding | `docint/chunking.py`, `docint/privacy/`, `docint/safety/`, `docint/model.py` | the unified model, chunks with a where-am-I line, personal-data masking, the prompt-injection screen |
| 5 Graph building | `docint/graph/` | ontology, extractors, checker, entity resolution layers, references, communities, curation, evaluation |
| 6 Knowledge stores | `docint/memory_store.py`, `docint/integrity.py`, `docint/search/indexing.py`, `docint/graph/memory_store.py` and `adapters/` | the stores behind their ports, and the integrity rules |
| 7 Use and operate | `docint/search/`, `docint/qa/`, `docint/access.py`, `docint/ops/` | retrievers and re-ranking, router, handlers, the answer ladder, the requester and the access scope of a question, audit, gaps, metrics, canary, re-ingest, the spend cap |
| The pipeline | `docint/pipeline.py` | runs stages 1 to 4 for each entry and collects the result |
| Who is asking | `auth/`, `adapters/auth/`, `api/`, `wiring/auth.py`, `wiring/api.py`, `cli/auth.py`, `cli/requester.py`, `cli/serve.py` | token checks, the principal map, group freshness (token or live), sign-in on the command line, the HTTP API; `docint/access.py` never sees a token |

## The first slice

The appliance-manual slice has its own packages, which share the database and the command line with the document layer.

| Package | What it holds |
|---|---|
| `domain/` | the plain data types: entities, answers, release records, health items |
| `ports.py` | the interfaces the rest of the code depends on |
| `ingest/` | catalog, readers, table extraction, interpretation, validation, passages |
| `release/` | candidate build, the six gates, fault injection, switching and rollback |
| `retrieval/` | passage stores and scorers (an adapter layer: the core sees only the ports) |
| `answering/` | the router, intent handlers, support check and answer text |

## Layers

| Layer | Packages | May import |
|---|---|---|
| Core | `domain/` (standard library only), `ports.py`, `ingest/`, `release/`, `answering/`, `docint/`, `auth/` | other core packages and the standard library; `docint/` and `auth/` open no network connection |
| Adapters | `adapters/`, `retrieval/` | the core, the Neo4j driver, and for `adapters/auth/` PyJWT, keyring and HTTP to Keycloak |
| Cross-cutting | `config.py`, `logging_config.py`, `telemetry.py`, `tls.py` | the standard library and their own libraries (OpenTelemetry, cryptography). The core reaches tracing only through the `RetrievalTracer` port, which the wiring fills with `Telemetry` |
| Wiring | `wiring/`, `composition.py` | everything. `composition.py` is the only place that names a concrete adapter; registries such as `OCR_ENGINES` and `NAMED_JUDGES` name the choosable ones |
| Entry points | `cli/` (`__init__.py`, `docs.py`, `ops.py`, `release.py`, `auth.py`, `requester.py`, `serve.py`), `api/` (including `metrics.py` behind `GET /metrics`), `demo.py` | the wiring and the core |

Every external system sits behind a port: the database, the passage store, OCR, the malware scanner, the chart reader,
the extraction model, the answer writer, the embedder, the re-ranker, the name detector, the community detector, the
token verifier, the token store, the membership source and the clock. A different implementation is one new class plus one line in
`composition.py`; the extension recipes in the [project reference](reference.md#extending-it) show five examples.

## Why it is split this way

- A reader, an extractor or a gate is small enough to read in one sitting and to test without a database.
- Every adapter has an in-memory twin, so the unit tests and `./run.sh offline-demo` need no Docker.
- The stage guides, the stage checklist and this page use the same stage names, and a test keeps the checklist in step
  with the code.

## Where to read next

- [The flow guides](flow/README.md) follow one sample through the seven stages.
- [The design notes](design-notes.md) explain the choices behind the structure.
- [The CLI reference](cli.md) maps each command to the stage it runs.
