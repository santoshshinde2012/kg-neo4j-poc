# Scope decisions and article notes

This POC is companion code for the draft "Graph Plus Documents: A Hybrid Design for Product-Label Questions". It also
takes the parts of "From PDF Pages to Graph Facts" and "A Document Intelligence Strategy for AgTech Questions" that a
first slice needs. The drafts themselves are not changed by this repository.

## Scope decisions

| Decision | Why |
|---|---|
| Neo4j 2026.10.2 Community in Docker, no APOC | The current release at build time. Nothing in the slice needs APOC; plain Cypher 25 covers writes, deletes in batches and full-text search. |
| One database, every node carries `release_id` | Community edition has one user database. A property scope gives candidate isolation and rollback without Enterprise features. |
| Passages stored in a Neo4j full-text index by default, with file-backed alternatives | Keeps `./run.sh up` to one container while the passage store stays a separate artifact behind its own ports. `file-keyword` and `file-vector` prove the graph and passage stores can be separate systems. |
| `UseInstruction` as the intermediary node | The article's main modeling point: the rate, unit, timing, method, market and footnotes belong to one scoped instruction, not to product-to-crop edges. |
| Rule-based table extraction, hashing embedder, template composer | Deterministic, offline and free of keys. Each sits behind a port, so a model-backed implementation can replace it without changing the evidence checks. |
| Required fields enforced in code | Existence and node key constraints are Enterprise-only. The contract validator and the graph integrity gate enforce them instead. |
| Two question forms only | "Which products are labeled for X against Y (and at what rate)" and "What does the X label say about Y" are enough to show graph-first and documents-first routing. Other questions return `unsupported_question` instead of a guess. |
| Market is required for a rate, and method when a product has more than one | Mirrors the article's "if the question lacks required context, ask for it or present only the conditional label entries". |
| Golden questions are a blocking gate | The article lists golden questions among the release checks; the POC fails a candidate that changes their expected answers. |
| Placeholder data only | No real product, crop, pest or rate appears anywhere. |

## Coverage of "Graph Plus Documents"

| Article section | In the POC |
|---|---|
| Why this question is hard (relationship vs document question) | Router intents, `_which` graph path and `_what` passage path in `answering/service.py` |
| The five-step first slice | Step 1 `ingest/catalog.py`, `ingest/acquire.py`; step 2 `ingest/readers/`; step 3 `ingest/extract/`, `ingest/interpret.py`; step 4 `ingest/extract/consolidate.py`, `ingest/resolve.py`, `ingest/validate.py`; step 5 `adapters/neo4j_graph.py` and the passage stores |
| Walk-through: route, resolve, parameterized Cypher, retrieve with filters, answer with evidence | `QuestionAnswerer.answer`, `Neo4jGraphStore` constant statements, `EvidenceJoiner`, composer |
| Use-instruction records with context | `UseInstruction` in `domain/model.py`, graph model in the README |
| Assertion-to-passage support check | `answering/support.py`, used at answer time and by the `evidence-alignment` gate |
| Empty graph result is not "no labeled use" | `AnswerStatus.NO_EXTRACTED_ASSERTION` with document leads |
| Ambiguous names and missing context | `AMBIGUOUS_NAME`, `UNKNOWN_NAME`, `NEEDS_CONTEXT` with conditional entries |
| Unchecked sources (bulletins, state restrictions) | Every answer lists them under `Unchecked:` |
| Ontology contract | `domain/ontology.py`, constraints and indexes in `Neo4jGraphStore.ensure_schema`, `graph-integrity` gate |
| Release: candidate, golden plus integrity checks, immutable manifest, pin once, retain last good | `release/manager.py`, `release/checks.py`, `ReleaseManifest`, `ActivePointer`, `rollback` |
| Not atomic across stores; verify retrieval independently | Completion markers per store, `retrieval-visibility` gate, `evidence_unavailable` when a pinned release is unreadable |
| Open areas | See "Not covered" below |

## Coverage of "From PDF Pages to Graph Facts"

| Idea | In the POC |
|---|---|
| Page text, then a schema-shaped task, then graph facts | Readers produce pages; `MarkdownTableExtractor` parses only tables whose header matches the contract; `RowInterpreter` produces drafts |
| A footnote stays with its row | Row passages include the row, its header and the footnote text; drafts carry qualifier markers and texts; the support check requires each footnote |
| Tables that continue onto the next page | `FragmentConsolidator` merges only when the document version and header match, pages are consecutive and the fragment starts its page |
| Loss points are detected, not hidden | Unknown units, unknown names, missing footnotes and out-of-range rates are held for review with a reason; unsupported formats are reported |
| Catalog and label disagreement | Reported as a warning; catalog identity kept, label text kept as evidence |

## Coverage of "A Document Intelligence Strategy for AgTech Questions"

| Idea | In the POC |
|---|---|
| Reader registry by format | `ReaderRegistry`, `UnsupportedFormatError`, unsupported files counted in `document-coverage` |
| Assertions with evidence and extraction run | `UseInstruction` carries document version, SHA-256, page, section, row, passage id and extraction run |
| Phased path, first slice before breadth | The POC is phase one only |
| Authorization, withdrawals and corrections | Not covered (see below) |

## Not covered in this slice

- Permissions and authorization before retrieval.
- Applicable time versus recorded time, and supersession rules beyond recording `supersedes_version`.
- Source withdrawal and correction propagation into published answers and caches.
- Answer caches.
- OCR, multimodal page models, standalone images and chart reading (for example rate-conversion charts). Scans are
  reported as unsupported.
- Object storage, managed knowledge bases and hosted models.
- Reading raw extracted text as a fallback when a table cannot be parsed.
- Evaluation metrics beyond the golden questions.
- Indexing the additional sources a label can direct readers to.

## Where the drafts and the POC differ

These are notes for the author. The drafts were not edited.

1. **The figures flatten the model the text warns against.** The cover figure draws Product A with direct arrows to
   Crop B, Pest C and Label v3, and the ontology contract figure shows `Product -[LABELLED_FOR]-> Crop` with "label
   version" as a Product property. The text says flattening into product-to-crop and product-to-pest edges "could
   combine instructions that never belonged together" and recommends an intermediary use-instruction node. The POC
   follows the text: `UseInstruction` links product, crop, pest and label version, and the label version lives on
   `LabelDocument`. The figure's `LABELLED_FOR` also uses British spelling.
2. **Companion code.** All four series READMEs say "Practical tier: A (... no companion code)". If this POC is
   published, that line would change.
3. **"Explicit filters" in Neo4j are post-filters.** Neo4j full-text search (the Cypher 25 `SEARCH` clause) has no
   inner filter, so release and document-version scoping is applied after the top hits are returned. A managed
   knowledge base with metadata pre-filtering behaves differently. With a large index a post-filter can silently
   drop relevant passages, so the article may want to say which kind of filter it assumes.
4. **The support check depends on row-aware chunking.** Checking that a passage states the crop, pest, rate, unit and
   footnote works only if a chunk keeps the header, the row and its footnote together. Generic fixed-size chunking can
   split them. The article could state that chunking must be row-aware for table passages.
5. **Contract enforcement depends on the edition.** Property existence and node key constraints are Enterprise-only,
   so on Community the "required fields" part of the contract is enforced in code, not by the database.
6. **API drift.** `db.index.fulltext.queryNodes` is deprecated in current Neo4j in favor of the `SEARCH` clause. Any
   Cypher shown in the article should use the newer form.
7. **Rollback depth.** "Retain the last good release" is implemented as one previous pointer, so rollback toggles
   between the last two releases. Switching to any older validated release is explicit (`release switch <id>`).
8. **Release isolation cost.** Without separate databases, every query must filter by release and old releases use
   space until discarded. The article's release section does not mention this cost for single-database setups.
