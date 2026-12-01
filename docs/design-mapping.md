# Design steps and the POC stages

**In:** the seven steps of the production design. **Out:** where each step lives in this proof of concept, what is only partly built, and what is left out.

Previous: [the docs index](README.md). Next: [the stage checklist](stage-checklist.md).

The production design has seven steps. The POC is organized in seven stages that cut the same work a little differently (the steps
for the knowledge graph, 4 to 6, are one stage here, and the POC splits the front door from the readers in its own way). This page
is the map between the two. All paths are under `src/kg_poc/`. For every box of every stage with its command and test, see the
[stage checklist](stage-checklist.md); for the packages, see the [code structure](architecture.md).

## The map

| Design step | What the design asks for | POC stage | Where it lives | Status |
|---|---|---|---|---|
| 1 Sources and front door | File checks, malware scan, OCR | 1 Business sources, 2 Intake, and OCR in 3 Content extraction | `docint/corpus.py`, `docint/archive.py`, `docint/frontdoor/`, `docint/acl.py`, `docint/ocr/`, `adapters/docint/` | Partial |
| 2 Readers and common model | Typed blocks with page and box proof, chunks, versions | 3 Content extraction, 4 Understanding | `docint/readers/`, `docint/pdf/`, `docint/charts/`, `docint/model.py`, `docint/chunking.py`, `docint/pipeline.py` | Mostly built |
| 3 Knowledge base | Embeddings, keyword index, ranked merge, re-rank | 6 Knowledge stores and the search half of 7 Use and operate | `docint/search/`, `adapters/neo4j_docint.py`, `adapters/docint/` (local models) | Built with the local models; partial on the offline fallbacks |
| 4 to 6 Knowledge graph | Mentions, entities, links, de-duplication, communities, Neo4j | 5 Graph building, 6 Knowledge stores | `docint/graph/`, `adapters/neo4j_entities.py`, `adapters/neo4j_communities.py`, `adapters/neo4j_leiden.py` | Built |
| 7 Retrieval and safe answer | Router, graph walk, read-only queries, support check, decline | 7 Use and operate | `docint/qa/`, `docint/access.py`, `docint/safety/`, `docint/ops/` | Built, with limits |

## Step by step

### Step 1: Sources and front door

| Part of the step | In the POC | Status |
|---|---|---|
| Sources | A folder with an optional `manifest.json`, and ZIP archives expanded into their members (`docint/corpus.py`, `docint/archive.py`) | Partial: files from a folder only. Connectors to source systems, change feeds and scheduled pulls are out of scope |
| File checks | Type detection by content, a size limit, password-protected files, executables, macros and active content in PDFs and Office files (`docint/frontdoor/`) | Built |
| Malware scan | ClamAV when it is installed, a built-in signature check otherwise, and a stub for tests; `KG_MALWARE_SCANNER` picks one (`docint/frontdoor/scanners.py`) | Built. The signature check only knows the test pattern and a few markers, so it is not a substitute for a real scanner |
| OCR | Apple Vision on macOS, Tesseract where installed, and none otherwise; `KG_OCR` picks one (`docint/ocr/`, `adapters/docint/`) | Partial: scanned pages are read, handwriting is unverified, and no engine is bundled |
| Access rules | Read from the source at intake and stored with the document (`docint/acl.py`) | Built: they are enforced on every question (`docint/access.py`) |
| Quarantine and review | A rejected file is listed with its reason and sent to a review list; there is no quarantine store or reviewer screen | Partial |

### Step 2: Readers and common model

| Part of the step | In the POC | Status |
|---|---|---|
| Readers | One reader per file type: PDF, Word, Excel, PowerPoint, text, CSV, JSON, XML, HTML, Markdown, and more (`docint/readers/`, `docint/pdf/`); the legacy Office formats convert through LibreOffice or `textutil` | Built. See [document types](document-types.md) |
| Typed blocks with page and box proof | Every block has a kind (paragraph, heading, list, table, figure, form field, and hidden kinds such as comments and speaker notes), a page, a box on the page and the parser that read it (`docint/model.py`) | Built for the formats that have pages. Formats without pages (text, CSV) carry page 1 and no box |
| Chunks | Cut at section edges with a where-am-I line (`docint/chunking.py`) | Built |
| Versions | A document id includes its version, with valid-from and valid-to dates, and a question can ask what was true on a date (`docint/model.py`, `docint/pipeline.py`) | Built |
| Personal-data masking | Patterns with checksums for email, phone, card, IBAN and national id, plus person names from a spaCy model in prose and person columns (`docint/privacy/redaction.py`, `adapters/docint/spacy_names.py`) | Built; names need the local models, are English only and not exhaustive |
| Pictures and charts | Chart data from files that hold it; a vision model through Ollama for the rest | Partial: vector charts and PDF equations are not read |

### Step 3: Knowledge base

| Part of the step | In the POC | Status |
|---|---|---|
| Embeddings | A local sentence-transformers model (`adapters/docint/sentence_embedder.py`), or an Ollama model when `KG_EMBED_MODEL` is set, or a hashing embedder as the offline fallback (`docint/search/embedding.py`) | Built with the local models (`./run.sh models`); partial offline, where the fallback matches words, not meaning |
| Keyword index | Neo4j full-text index, or a file index offline (`adapters/neo4j_docint.py`, `docint/search/retrievers.py`) | Built |
| Ranked merge | Reciprocal rank fusion of the vector and keyword lists (`docint/search/retrievers.py`) | Built |
| Re-rank | A cross-encoder (`adapters/docint/cross_encoder_reranker.py`), with the word-overlap re-ranker as the offline fallback, both behind one port (`docint/search/rerank.py`) | Built with the local models; partial offline |
| Access filter | Inside both indexes, so a chunk the requester may not read never ranks (`docint/search/service.py`) | Built |

### Steps 4 to 6: Knowledge graph

| Part of the step | In the POC | Status |
|---|---|---|
| Mentions | Every place a name appears, with its chunk and page (`docint/graph/extractors/`) | Built: rule-based; an Ollama extractor exists and is tested with a fake only |
| Entities and links | An ontology with a checker; a link that breaks it is dropped (`docint/graph/ontology.py`, `docint/graph/checker.py`) | Built |
| De-duplication | Five layers of entity resolution; merges are decided by rules or a person and can be undone (`docint/graph/resolution/`) | Built |
| Communities | Leiden through Neo4j Graph Data Science, with extractive reports; Louvain in plain Python is the offline fallback (`docint/graph/communities/`, `adapters/neo4j_leiden.py`) | Built |
| Neo4j | Documents, sections, chunks, mentions, entities, facts and communities in one database, with full-text and vector indexes | Built on the Community edition: no read-only user and no existence constraints, so the code guards read-only queries and checks the rules at release time |

### Step 7: Retrieval and safe answer

| Part of the step | In the POC | Status |
|---|---|---|
| Router | Readable rules in order, each naming its path and why (`docint/qa/router.py`) | Built |
| Graph walk | A bounded walk from the entities a question names, with the access check on every hop (`docint/qa/graph_walk.py`) | Built |
| Read-only queries | Counts and lists run as Cypher built from templates, checked by a read-only guard and bound to the readable documents (`docint/qa/cypher.py`) | Built |
| Support check | A claim in an answer is kept only when a cited piece of evidence supports it (`docint/qa/writer.py`) | Built |
| Decline | An answer ladder from answer to warning to partial to decline, decided outside the model (`docint/qa/policy.py`) | Built |
| Injection screen | A pattern list over the question and the text it reads (`docint/safety/injection.py`) | Partial: it catches common phrasings, not every attack |
| Audit, feedback, gaps, metrics | Append-only audit trail, thumbs, a gap log, metrics and a canary (`docint/ops/`) | Built as commands; no web screen |
| Who is asking | Keycloak sign-in: the command line logs in with a device code, the HTTP API checks a bearer token on every request; group paths map to the source's groups (`auth/`, `adapters/auth/`, `api/`) | Built; typed names stay as a labeled offline mode ([sign-in](sign-in.md)) |
| Rights changes | A group change in Keycloak applies on the next request (live) or at token expiry; a rights change at the source applies after `docs acl-refresh` (`auth/membership.py`, `docint/ops/acl_refresh.py`) | Built |
| Unmapped principals | A source group rule no sign-in group grants, or a group path the map does not name, is denied and reported at intake and at every refresh (`auth/principals.py`, `docint/ops/principals.py`) | Built |
| Leakage across users | Seeded random requesters, the same questions for several users, a planted note that says to ignore the rules, and no carry-over between requests (`tests/unit/test_leakage.py`) | Built |

## Partial and out of scope

Partial means the part works and has a stated limit; out of scope means it is not built and not claimed.

| Item | Where | Status |
|---|---|---|
| Source connectors, change feeds, schedulers | Step 1 | Out of scope: files come from a folder |
| Quarantine store and reviewer screen | Step 1 | Out of scope |
| Handwriting and low-quality scans | Step 1 | Partial: not verified |
| PDF equations, vector charts, ruled-only tables | Step 2 | Partial |
| Embeddings that capture meaning, a learned re-ranker | Step 3 | Built with the local models (`./run.sh models`); partial on the offline fallbacks, which are word-based |
| A vector index outside Neo4j | Step 3 | Out of scope; `ChunkBackend` is the port to implement |
| A model-written community report | Steps 4 to 6 | Out of scope: reports are extractive |
| A read-only database user and existence constraints | Step 7 | Out of scope on the Community edition; code guards and release checks stand in |
| A user interface | Step 7 | Out of scope: everything is a command |
| Languages other than English, live web data, writing back to sources | All | Out of scope |
| Clustering, online backup, dashboards and alerting | Operations | Out of scope: [infrastructure](infrastructure.md) and [production readiness](production-readiness.md) say what a deployment would add |
