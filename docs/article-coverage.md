# Article coverage

This page lists every point in the two companion articles ("Knowledge Graph on Neo4j, Article 1: The Problem and Our
Approach" and "Article 2: The Solution, Built Step by Step") and says where this proof of concept shows it: the file,
the command and the test. It is the checklist the extension work follows, and a test keeps it honest.

The articles describe a system for business documents (contracts, vendors, policies). The proof of concept grew out of
an appliance-manual slice, so the extension adds a second, article-shaped layer beside it: the same Neo4j, the same
`./run.sh verify`, a contract and vendor sample, and the article's own words for nodes and relationships. The existing
release gates, rollback and walkthrough stay as they are.

## How to read this page

| Status | Meaning |
|---|---|
| covered | Implemented and tested here. The proof column names the file, command and test. |
| partial | Part of the point is implemented. The proof column says what exists and which part finishes it. |
| doc-only | A scope, cost, infrastructure or decision point. This page records it and maps it to what the POC does show. Nothing is built. |
| external | Out of scope for this work and for these two articles. Covered in a separate access-control article and POC. |
| planned | Not built yet. The proof column names the part that builds it. |

**178 points:** 121 covered, 17 partial, 29 doc-only, 11 external, 0 planned.

## Parts of the extension

| Part | Adds |
|---|---|
| 1 | This checklist and the test that keeps it true |
| 2 | The article vocabulary in the model: Document, Section, Chunk with neighbors and a "where am I" line, Mention, valid dates |
| 3 | Document types: front door, a reader for each file type, tables, charts, scans, a support matrix and a sample PDF |
| 4 | Ontology, extraction with confidence, entity resolution in layers, SAME_AS and REFERS_TO |
| 5 | Hybrid search: Neo4j vector index, full-text and reciprocal rank fusion |
| 6 | Router, the four-rung answer ladder, conflicts, guarded text-to-Cypher |
| 7 | PII redaction, audit log, gap log, canary questions, monitoring metrics |
| 8 | Communities (Louvain or label propagation in pure Python, since Graph Data Science is not in Community) |
| 9 | Rollout phase gates, decision register, figures and the regenerated walkthrough |

Access control is not part of this work. The author is writing a separate article and proof of concept for it (with
Keycloak or the best alternative, end to end). Every access point below is marked external.

## Stage checklist

The target architecture has seven stages. This table has one row for every box in the figure below, in the same
order and with the same names, and a test checks that the two match. Status is `covered` or `partial`; the note says
what is not verifiable here or not built. Each stage has a step-by-step guide with a real input and output for every
box in [flow/README.md](flow/README.md).

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/stage-map-dark.svg">
  <img src="images/stage-map-light.svg" alt="The seven stages of the architecture, left to right: business sources, intake, content extraction, understanding, graph building, knowledge stores, and use and operate, with every box listed in the stage checklist table." width="900">
</picture>

| Stage | Box | Status | Code | Command | Test | Note |
|---|---|---|---|---|---|---|
| 1 Business sources | PPT | covered | `src/kg_poc/docint/readers/pptx.py` | `./run.sh docs ingest data/docint/types` | `tests/unit/test_docint_office_readers.py` | Legacy .ppt needs LibreOffice; converted for real in `tests/unit/test_real_tools.py` |
| 1 Business sources | PDF | covered | `src/kg_poc/docint/pdf/reader.py` | `./run.sh docs ingest data/docint/types` | `tests/unit/test_docint_pdf.py` | - |
| 1 Business sources | DOCX, DOC | covered | `src/kg_poc/docint/readers/docx.py`, `src/kg_poc/docint/readers/legacy.py` | `./run.sh docs ingest data/docint/types` | `tests/unit/test_docint_stages.py` | DOC converts with textutil (macOS) or LibreOffice |
| 1 Business sources | Excel | covered | `src/kg_poc/docint/readers/xlsx.py` | `./run.sh docs ingest data/docint/types` | `tests/unit/test_docint_office_readers.py` | Legacy .xls needs LibreOffice |
| 1 Business sources | Text | covered | `src/kg_poc/docint/readers/text.py` | `./run.sh docs ingest data/docint/types` | `tests/unit/test_docint_text_readers.py` | - |
| 1 Business sources | CSV, JSON, XML | covered | `src/kg_poc/docint/readers/csv_reader.py`, `src/kg_poc/docint/readers/structured.py` | `./run.sh docs ingest data/docint/types` | `tests/unit/test_docint_text_readers.py` | - |
| 1 Business sources | HTML, MD | covered | `src/kg_poc/docint/readers/html.py`, `src/kg_poc/docint/readers/markdown.py` | `./run.sh docs ingest data/docint/types` | `tests/unit/test_docint_text_readers.py` | - |
| 2 Intake | Detect type | covered | `src/kg_poc/docint/frontdoor/types.py` | `./run.sh docs ingest data/docint/types` | `tests/unit/test_docint_protect.py` | - |
| 2 Intake | Malware scan | covered | `src/kg_poc/docint/frontdoor/scanners.py` | `./run.sh docs ingest data/docint/types` | `tests/unit/test_docint_protect.py` | ClamAV adapter tested with a fake program and with the real `clamscan` (`tests/unit/test_real_tools.py`) |
| 2 Intake | Capture ACL | covered | `src/kg_poc/docint/acl.py` | `./run.sh docs ingest data/docint/types` | `tests/unit/test_docint_protect.py` | Kept as metadata only; enforcement is in the separate access-control article |
| 3 Content extraction | Text and layout | covered | `src/kg_poc/docint/pdf/text.py`, `src/kg_poc/docint/pdf/furniture.py` | `./run.sh docs ingest data/docint/types` | `tests/unit/test_docint_pdf.py` | - |
| 3 Content extraction | Equations | partial | `src/kg_poc/docint/readers/docx.py`, `src/kg_poc/docint/readers/html.py`, `src/kg_poc/docint/readers/pptx.py`, `src/kg_poc/docint/readers/markdown.py` | `./run.sh docs ingest data/docint/types` | `tests/unit/test_docint_stages.py` | PDF equations are not extracted |
| 3 Content extraction | Forms | covered | `src/kg_poc/docint/pdf/forms.py` | `./run.sh docs ingest data/docint/types` | `tests/unit/test_docint_pdf.py` | - |
| 3 Content extraction | Images | covered | `src/kg_poc/docint/pictures.py` | `./run.sh docs ingest data/docint/types` | `tests/unit/test_docint_pdf.py` | - |
| 3 Content extraction | Charts | covered | `src/kg_poc/docint/charts/chain.py` | `./run.sh docs ingest data/docint/types` | `tests/unit/test_docint_pdf.py` | Vector charts are not read |
| 3 Content extraction | OCR | covered | `src/kg_poc/docint/ocr/ports.py` | `./run.sh docs ingest data/docint/types` | `tests/unit/test_docint_pdf.py` | Apple Vision on macOS; Tesseract absent here; handwriting unverified |
| 3 Content extraction | Tables | covered | `src/kg_poc/docint/pdf/tables.py` | `./run.sh docs ingest data/docint/types` | `tests/unit/test_docint_pdf.py` | Ruled-only tables are not detected |
| 4 Understanding | Vision model | covered | `src/kg_poc/docint/charts/ollama.py` | `./run.sh docs ingest data/docint/types` | `tests/unit/test_docint_pdf.py` | Ollama vision tested with a fake post only |
| 4 Understanding | Unified doc model | covered | `src/kg_poc/docint/model.py` | `./run.sh docs show --doc ACME-SUPPLY@1` | `tests/unit/test_docint_pipeline.py` | - |
| 4 Understanding | Chunking | covered | `src/kg_poc/docint/chunking.py` | `./run.sh docs show --doc ACME-SUPPLY@1` | `tests/unit/test_docint_chunking.py` | - |
| 4 Understanding | PII redaction | covered | `src/kg_poc/docint/privacy/redaction.py` | `./run.sh docs redact "Call Asha Rao on 98765 43210"` | `tests/unit/test_docint_protect.py` | - |
| 5 Graph building | Ontology | covered | `src/kg_poc/docint/graph/checker.py` | `./run.sh docs graph build` | `tests/unit/test_docint_graph.py` | - |
| 5 Graph building | Entities and relations | covered | `src/kg_poc/docint/graph/extractors/rules.py` | `./run.sh docs graph build` | `tests/unit/test_docint_graph.py` | Rule-based extractor; LLM extractor tested with a fake post only |
| 5 Graph building | Entity resolution | covered | `src/kg_poc/docint/graph/resolution/layers.py` | `./run.sh docs graph review` | `tests/unit/test_docint_graph.py` | - |
| 5 Graph building | Communities and reports | covered | `src/kg_poc/docint/graph/communities/service.py` | `./run.sh docs graph communities` | `tests/unit/test_docint_communities.py` | Louvain in pure Python, not GDS Leiden |
| 6 Knowledge stores | Knowledge graph | covered | `src/kg_poc/adapters/neo4j_entities.py` | `./run.sh docs graph build` | `tests/integration/test_neo4j_adapters.py` | - |
| 6 Knowledge stores | Vector index | covered | `src/kg_poc/docint/search/embedding.py` | `./run.sh docs index` | `tests/unit/test_docint_search.py` | Hashing embedder matches words, not meaning |
| 6 Knowledge stores | Provenance and versions | covered | `src/kg_poc/adapters/neo4j_docint.py` | `./run.sh docs show` | `tests/integration/test_neo4j_adapters.py` | - |
| 6 Knowledge stores | Keyword index | covered | `src/kg_poc/docint/search/retrievers.py` | `./run.sh docs search "payment terms" --mode keyword` | `tests/unit/test_docint_search.py` | - |
| 7 Use and operate | Hybrid retrieval | covered | `src/kg_poc/docint/search/service.py` | `./run.sh docs search "payment terms" --mode hybrid` | `tests/unit/test_docint_search.py` | - |
| 7 Use and operate | LLM answers with citations | covered | `src/kg_poc/docint/qa/service.py` | `./run.sh docs ask "What are the payment terms?"` | `tests/unit/test_docint_qa.py` | Ollama writer tested with a fake post only |
| 7 Use and operate | Business users | partial | `src/kg_poc/docint/ops/feedback.py` | `./run.sh docs feedback` | `tests/unit/test_docint_operate.py` | Command line only; no web screen |
| 7 Use and operate | Monitoring and re-ingest | covered | `src/kg_poc/docint/ops/metrics.py`, `src/kg_poc/docint/ops/reingest.py` | `./run.sh docs reingest --dry-run` | `tests/unit/test_docint_stages.py` | - |


## Article 1

| ID | Point in the article | Status | Proof (file, command, test) |
|---|---|---|---|
| A1-01 | Two stores over one source text: a knowledge base (what does the document say) and a graph (how things connect) | covered | the knowledge base (passages, keyword and vector indexes) and the graph over the same documents: `docs/document-walkthrough.md`, `src/kg_poc/docint/graph/service.py`, `src/kg_poc/docint/memory_store.py`; the appliance slice: `docs/design-notes.md` |
| A1-02 | Multi-document question ("which contracts with Vendor X also mention product Y") | covered | `src/kg_poc/docint/qa/cypher.py` (`contracts_with_product` template); `./run.sh docs ask "Which contracts with ABC Ltd also mention Widget-X?"`; `tests/unit/test_docint_qa.py` |
| A1-03 | Scope: PPT/PPTX, PDF (digital and scanned), DOC/DOCX, XLS/XLSX, plain text, CSV/TSV/JSON/XML, HTML/Markdown/RTF/ODT/EPUB, images, ZIP | covered | every listed type has a reader in `src/kg_poc/docint/readers/` and `src/kg_poc/docint/pdf/reader.py`; matrix in `docs/document-types.md`; `tests/unit/test_docint_samples.py` reads one file of each type |
| A1-04 | Scope: text, tables, charts, images, forms, comments, tracked changes, speaker notes, equations, code, handwriting, stamps | partial | text, tables, charts, images, forms, comments, tracked changes, speaker notes, equations and code are read (`docs/document-types.md`); handwriting and stamps are not |
| A1-05 | Question answering with sources | covered | `./run.sh ask`; `tests/unit/test_answering.py` |
| A1-06 | Safe behavior when the answer is not there | covered | answer statuses in `src/kg_poc/domain/answers.py`; `tests/unit/test_answering.py` |
| A1-07 | Access control: people only see what they can open | external | Covered in a separate access-control article and POC (out of scope here) |
| A1-08 | English only in version 1; not in version 1: other languages, write-back, live web data | doc-only | scope note in `docs/article-coverage.md`; decisions 9 and 14 in `docs/rollout.md` |
| A1-09 | Glossary: RAG (find pieces first, then answer from them) | covered | `src/kg_poc/answering/service.py` |
| A1-10 | Glossary: embedding (numbers that capture meaning) | covered | `src/kg_poc/docint/search/embedding.py` (hashing and Ollama embedders); vector index `chunk_vec` in `src/kg_poc/adapters/neo4j_search.py` |
| A1-11 | Glossary: chunk (a small piece that makes sense alone) | covered | `src/kg_poc/docint/chunking.py`; `tests/unit/test_docint_chunking.py` |
| A1-12 | Glossary: ontology (short list of kinds of things and links) | covered | `src/kg_poc/docint/graph/ontology.py` (13 classes, 6 relations, one-line descriptions); `src/kg_poc/domain/ontology.py` for the appliance slice |
| A1-13 | Glossary: entity (one real thing in the documents) | covered | `src/kg_poc/docint/graph/model.py` Entity and Mention; `./run.sh docs graph show --name "ABC Limited"` |
| A1-14 | Glossary: ACL | external | Covered in a separate access-control article and POC |
| A1-15 | Glossary: OCR (a picture of text becomes text) | covered | `src/kg_poc/docint/ocr/ports.py` with Tesseract and Apple Vision engines; `tests/unit/test_docint_pdf.py` |
| A1-16 | Glossary: Leiden (groups of connected facts become themes) | partial | concept explained in `docs/communities.md`; the grouping is Louvain because Leiden needs the Graph Data Science library (`docs/infrastructure.md`) |
| A1-17 | Glossary: text-to-Cypher (model writes a query, we check it first) | covered | `src/kg_poc/docint/qa/cypher.py` (planner writes, guard checks, runner reads); `tests/unit/test_docint_qa.py` |
| A1-F01 | FAQ: is the graph worth the cost (start with the knowledge base, add the graph where links matter, router tries the cheaper path) | covered | `src/kg_poc/docint/qa/router.py` (plain search first, fallback to the cheaper path); `docs/answers.md`; `tests/unit/test_docint_qa.py` |
| A1-F02 | FAQ: does GraphRAG work on large collections (pilot, measure cost per 1,000 pages) | partial | `src/kg_poc/docint/ops/metrics.py` (cost per 1,000 pages measured on the machine used); the pilot advice is in part 9 |
| A1-F03 | FAQ: will the model invent labels (strict ontology, drop unlisted items, checker, test set after every prompt change) | covered | `src/kg_poc/docint/graph/checker.py` drops anything the ontology does not allow; `./run.sh docs graph eval` is the marked-sample test to run after every prompt change; `tests/unit/test_docint_graph.py` |
| A1-F04 | FAQ: duplicates (layered matching, SAME_AS so a merge can be undone, review of unsure ones) | covered | `src/kg_poc/docint/graph/resolution/layers.py` (five layers), SAME_AS links and undo in `src/kg_poc/docint/graph/service.py`; `./run.sh docs graph review` |
| A1-F05 | FAQ: can we trust tables and charts (rules for sheets, table parser, vision model with second check, number next to page image) | partial | tables are data (`src/kg_poc/docint/pdf/tables.py`); chart data from Office files and from pictures with a confidence (`src/kg_poc/docint/charts/ollama.py` checks a vision model against printed numbers); the answer-time number-next-to-page-image check is in part 6 |
| A1-F06 | FAQ: keeping facts fresh (versions with valid dates, re-ingest on change, drop facts with no live evidence) | covered | valid dates and replace-on-rewrite in `src/kg_poc/docint/memory_store.py`; `./run.sh docs graph prune` drops facts with no live evidence; release rollback in `src/kg_poc/release/manager.py` |
| A1-F07 | FAQ: two documents disagree (keep both with date and source, say which is newest) | covered | `src/kg_poc/docint/qa/conflicts.py`; `./run.sh docs ask "How many days notice to end the Acme supply agreement?"`; `tests/unit/test_docint_qa.py` |
| A1-F08 | FAQ: big-picture questions (community summaries with Leiden) | partial | `src/kg_poc/docint/graph/communities/detect.py` (Louvain; Leiden needs the Graph Data Science library, which is not in Community); `docs/communities.md`; `tests/unit/test_docint_communities.py` |
| A1-F09 | FAQ: is text-to-Cypher safe (read-only, templates for top questions, limits, one retry) | covered | `src/kg_poc/docint/qa/cypher.py` (`CypherGuard`, templates, limits, one retry), `src/kg_poc/adapters/neo4j_readonly.py` (read access); `tests/integration/test_neo4j_adapters.py` (a write is refused) |
| A1-F10 | FAQ: how do we test it (golden set, faithfulness, context precision, context recall, answer relevance) | covered | `src/kg_poc/docint/ops/quality.py` (faithfulness, context precision, context recall, answer relevance), `src/kg_poc/release/checks.py` (golden gate); `./run.sh docs quality`; `tests/unit/test_docint_operate.py` |
| A1-F11 | FAQ: keeping up with Neo4j changes (SEARCH clause, pinned version, one thin database layer) | covered | `docker-compose.yml` digest pin; `src/kg_poc/adapters/`; `docs/running.md` |
| A1-F12 | FAQ: long-context models (retrieval still needed for proof, freshness, cost) | doc-only | answered in `docs/infrastructure.md` (short answers): retrieval is still needed for proof, freshness and cost |
| A1-F13 | FAQ: should agents pick their own tools (fixed router first, a few safe tools later, with logs) | covered | `src/kg_poc/docint/qa/router.py` is a fixed rule router with logged reasons; no agent picks tools; `tests/unit/test_docint_qa.py` |
| A1-F14 | FAQ: scanned or handwritten pages (OCR plus vision, quality score, warning on weak scans) | covered | OCR with a confidence per block, weak scans flagged, no-engine warning (`src/kg_poc/docint/pictures.py`); handwriting not verified; `tests/unit/test_docint_pdf.py` |
| A1-F15 | FAQ: a file that tries to give orders (document text is data, no write tools, test before go-live) | covered | `src/kg_poc/docint/safety/injection.py` (flag at intake), `src/kg_poc/docint/qa/writer.py` (evidence fenced as data, claims checked), `src/kg_poc/docint/qa/cypher.py` (read-only path, no write tool); `docs/running.md`; `tests/unit/test_docint_operate.py` (a model that obeys an injected order) |
| A1-F16 | FAQ: a file is deleted (its chunks, mentions and sole-support facts are removed, audit logged) | covered | `src/kg_poc/docint/ops/deletion.py`, `src/kg_poc/adapters/neo4j_docint.py`; `./run.sh docs delete DOC_ID`; `tests/contracts/docstore_contract.py` (both stores), `tests/unit/test_docint_operate.py` |
| A1-F17 | FAQ: languages (English only in version 1) | doc-only | English only in version 1: decision 9 in `docs/rollout.md`; `docs/document-walkthrough.md` lists it under limits |
| A1-18 | Things we could not confirm (benchmarks, price lists, access-control options per edition) | doc-only | listed as unverified in `docs/infrastructure.md` (things that could not be confirmed) and `docs/rollout.md` |
| A1-19 | Approach picture: front door and readers, common model of typed blocks, clean chunks, knowledge base and graph in one Neo4j database, retrieval, answer ladder, cross-cutting security, quality, operations | covered | the approach picture is `docs/images/approach-light.svg` (built by `scripts/visuals/approach.py`), shown in `README.md` and `docs/document-walkthrough.md` |
| A1-20 | Choice: every file becomes typed blocks with file, page and box | covered | blocks carry file, page, box and parser; boxes from PDF text, tables, pictures and PPTX shapes (`src/kg_poc/docint/pdf/view.py`, `src/kg_poc/docint/readers/pptx.py`) |
| A1-21 | Choice: chunks carry a "where am I" line | covered | `src/kg_poc/docint/chunking.py` (context_line); `tests/unit/test_docint_chunking.py`; `./run.sh docs show --doc ACME-SUPPLY@1` |
| A1-22 | Choice: vectors and keywords together, merged by rank | covered | `src/kg_poc/docint/search/retrievers.py` FusedRetriever; `./run.sh docs search --mode hybrid` |
| A1-23 | Choice: a small ontology (8 to 15 kinds of things) written first | covered | `src/kg_poc/docint/graph/ontology.py` is written first and handed to a model extractor as its prompt |
| A1-24 | Choice: mentions first, then careful merging | covered | `src/kg_poc/docint/graph/service.py` stores Mentions first; `src/kg_poc/docint/graph/resolution/layers.py` merges carefully |
| A1-25 | Choice: a router picks the path (search, graph walk, read-only counts, community summaries) | covered | `src/kg_poc/docint/qa/router.py`, `src/kg_poc/docint/qa/handlers.py`; `./run.sh docs ask`; `tests/unit/test_docint_qa.py` |
| A1-26 | Choice: access checked before the model reads anything | external | Covered in a separate access-control article and POC |
| A1-27 | Choice: a golden question set and four gates decide each phase | covered | six release gates in `src/kg_poc/release/checks.py`; the four rollout gates and their commands are in `docs/rollout.md` |
| A1-28 | Promise one: a set fallback message so empty search never becomes an invented answer | covered | `src/kg_poc/answering/service.py`; `tests/unit/test_answering.py` |
| A1-29 | No answer cause 1: the information is not in our documents (closest related items labeled as related) | covered | `src/kg_poc/docint/qa/policy.py` (related items labeled "Related, not an answer"); `tests/unit/test_docint_qa.py` |
| A1-30 | No answer cause 2: it is there but search missed it (retry once with a rewritten question) | covered | `src/kg_poc/docint/qa/rewriter.py`, `src/kg_poc/docint/qa/service.py` (one retry); `tests/unit/test_docint_qa.py` |
| A1-31 | No answer cause 3: the documents disagree (show both with source, date, version) | covered | `src/kg_poc/docint/qa/conflicts.py`, `src/kg_poc/docint/qa/policy.py`; `tests/unit/test_docint_qa.py` |
| A1-32 | No answer cause 4: the question is unclear (ask one short question back with two or three choices) | covered | `src/kg_poc/docint/qa/ambiguity.py` (two or three choices); `./run.sh docs ask "How many days notice?"`; `tests/unit/test_docint_qa.py` |
| A1-33 | No answer cause 5: the person is not allowed to see it (same "could not find" reply) | external | Covered in a separate access-control article and POC |
| A1-34 | Answer ladder rung 1: answer (strong evidence, every claim cited) | covered | `answered` status; `tests/unit/test_answering.py` |
| A1-35 | Answer ladder rung 2: answer with a warning (thin, old or low-quality evidence) | covered | `src/kg_poc/docint/qa/policy.py` (warning rung); `tests/unit/test_docint_qa.py` |
| A1-36 | Answer ladder rung 3: partial answer (say which part is missing) | covered | `src/kg_poc/docint/qa/policy.py` (partial rung names the missing part); `tests/unit/test_docint_qa.py` |
| A1-37 | Answer ladder rung 4: decline (say what was searched, offer a next step) | covered | `src/kg_poc/docint/qa/policy.py` (says what was searched, offers a next step); `tests/unit/test_docint_qa.py` |
| A1-38 | Decide with checks outside the model: score and agreeing chunks, support check, evidence age, intake quality marks | covered | `src/kg_poc/docint/qa/policy.py` (support, evidence age, intake quality, conflicts, all outside the model); `tests/unit/test_docint_qa.py` |
| A1-39 | Thresholds set with a golden set that includes no-answer questions | covered | `data/docint/gold/answers.json` with no-answer questions; `./run.sh docs ask-eval`; `tests/unit/test_docint_qa.py` |
| A1-40 | Every "I don't know" goes to a gap log with a reason (six reasons) and a weekly review | covered | `src/kg_poc/docint/ops/gaps.py` (six reasons, weekly review), `src/kg_poc/docint/ops/observers.py`; `./run.sh docs gaps`; `tests/unit/test_docint_operate.py` |
| A1-41 | Unknown stays unknown in the graph: low confidence mark or leave it out | covered | `src/kg_poc/docint/graph/checker.py`: below 0.5 left out, 0.5 to 0.7 kept and marked low confidence; inferred roles get a lower confidence in `src/kg_poc/docint/graph/extractors/rules.py` |
| A1-42 | Company questions answered from company documents; general knowledge labeled as such | covered | `src/kg_poc/docint/qa/general.py` (labeled, off by default; the model path is unit-tested with a fake server only); `tests/unit/test_docint_qa.py` |
| A1-43 | Promise two rule: a fact is visible only if the person can see a document that proves it | external | Covered in a separate access-control article and POC |
| A1-44 | ACLs copied at intake onto Document, Chunk, Table, Mention; filter first; deny by default; keep ACLs fresh; check every hop | external | Covered in a separate access-control article and POC. Intake captures the source rules as metadata (`src/kg_poc/docint/acl.py`, `tests/unit/test_docint_protect.py`); nothing enforces them here |
| A1-45 | Community summaries built per access level and never mixed | external | Covered in a separate access-control article and POC |
| A1-46 | Treat document text as data (prompt injection), no tool that changes anything, tested | covered | `src/kg_poc/docint/safety/injection.py`, `src/kg_poc/docint/qa/writer.py`; `docs/running.md`; `tests/unit/test_docint_operate.py` |
| A1-47 | Protect personal data: mask in indexes, audit log, deletion removes facts only it supported | partial | `src/kg_poc/docint/privacy/redaction.py` (masking), `src/kg_poc/docint/ops/audit.py` (audit trail), `src/kg_poc/docint/ops/deletion.py` (delete cascade); encryption at rest and access control are deployment notes in part 9 |
| A1-48 | OWASP LLM list mapping and a red-team test before go-live | covered | the OWASP mapping is in `docs/protection.md`; the red-team test is `tests/unit/test_red_team.py` |
| A1-49 | Success test 1: most questions get a correct answer with the right source | covered | golden-questions gate; `./run.sh verify` |
| A1-50 | Success test 2: when we do not know, the system says so | covered | `data/docint/gold/answers.json` (declines are expected results); `./run.sh docs ask-eval`; `src/kg_poc/domain/answers.py` |
| A1-51 | Success test 3: nobody sees an answer built from a file they cannot open | external | Covered in a separate access-control article and POC |
| A1-52 | Key takeaways and sources | doc-only | advantages, limits and next steps close `docs/document-walkthrough.md`; unverified sources are listed in `docs/infrastructure.md` |

## Article 2

| ID | Point in the article | Status | Proof (file, command, test) |
|---|---|---|---|
| A2-01 | Step 1 front door: find the true file type, not only the extension | covered | `src/kg_poc/docint/frontdoor/types.py` (type from content, extension mismatch noted); `tests/unit/test_docint_text_readers.py` |
| A2-02 | Step 1 front door: scan for malware | covered | `src/kg_poc/docint/frontdoor/checks.py` (signatures), `src/kg_poc/docint/frontdoor/scanners.py` (ClamAV when installed, held when unscannable, stub for tests); `tests/unit/test_docint_protect.py` |
| A2-03 | Step 1 front door: check for password protection | covered | `src/kg_poc/docint/frontdoor/checks.py` (encrypted PDF, Office and ZIP stop at the door with a clear reason); `tests/unit/test_docint_text_readers.py` |
| A2-04 | Step 1 front door: remove duplicates | covered | `src/kg_poc/docint/pipeline.py` (same hash is a duplicate, sent to review); `tests/unit/test_docint_pipeline.py` |
| A2-05 | Step 1 front door: copy the file's access rights | external | Covered in a separate access-control article and POC |
| A2-06 | File type table: PPT/PPTX, PDF, DOCX/DOC, XLS/XLSX, plain text (text, tables, charts, images, main challenge) | covered | matrix by type and element with reader, library and test in `docs/document-types.md` |
| A2-07 | Rule: digital or scanned is decided per page, not per file | covered | `ScanExtractor` in `src/kg_poc/docint/pdf/pictures.py` decides per page; `tests/unit/test_docint_pdf.py` (page 3 of the mixed PDF) |
| A2-08 | Rule: tables are data, not pictures (rows, columns, merged cells, headers; cross-page tables joined) | covered | aligned-text tables and cross-page joins in `src/kg_poc/docint/pdf/tables.py` and `src/kg_poc/docint/pdf/reader.py`; merged cells in `src/kg_poc/docint/readers/html.py`, DOCX and XLSX readers; ruled-only tables listed as a limit |
| A2-09 | Rule: charts become numbers (data points, a short caption, keep the image) | partial | chart data from Office files (`src/kg_poc/docint/readers/chart_xml.py`) and from pictures (`src/kg_poc/docint/charts/ocr_paired.py`); the picture is kept; vector charts are not read |
| A2-10 | Rule: keep hidden things, labeled (comments, tracked changes, speaker notes, hidden sheets, metadata) | covered | hidden text, tracked deletions, comments, speaker notes, hidden slides, sheets and rows are kept and labeled hidden; `tests/unit/test_docint_office_readers.py` |
| A2-11 | Rule: remove noise (headers, footers, page numbers, watermarks) but keep as metadata | covered | headers and footers become document metadata (`src/kg_poc/docint/pdf/furniture.py`, `src/kg_poc/docint/chunking.py`); `tests/unit/test_docint_pdf.py` |
| A2-12 | Rule: open ZIP and embedded files, each inner file goes back through the front door as a child | covered | `src/kg_poc/docint/archive.py` (zip slip, file count, size and ratio limits; children get a parent_id and re-enter the front door, depth 3); `tests/unit/test_docint_text_readers.py` |
| A2-13 | Rule: never trust a file (parse with time and memory limits so one bad file fails alone) | covered | `src/kg_poc/docint/guards.py` runs each read in a child process with time, CPU and (Linux) memory limits; `tests/unit/test_docint_text_readers.py` |
| A2-14 | Rule: a failing reader sends the file to a review queue with the reason, never silently dropped | covered | `./run.sh ingest-report`; `tests/unit/test_pipeline.py` |
| A2-15 | Tools to try first: Docling for layout and tables, ColPali for page images | doc-only | docs/document-types.md names them as optional adapters; the POC uses local stdlib and pypdf readers |
| A2-16 | Step 2: every file becomes typed blocks (paragraph, heading, table, figure, form field, comment, equation, code) with file, page, box, parser version | covered | typed blocks in `src/kg_poc/docint/model.py` produced by every reader in `src/kg_poc/docint/readers/` and `src/kg_poc/docint/pdf/`; parser name on each block |
| A2-17 | Step 2: chunking in levels (Document, Section, Chunk, Table, Figure), never cut a table or list | covered | `src/kg_poc/docint/chunking.py`; `tests/unit/test_docint_chunking.py` (tables and lists never cut) |
| A2-18 | Step 2: each chunk remembers its section and its previous and next neighbors | covered | `src/kg_poc/adapters/neo4j_docint.py` (NEXT links); `tests/contracts/docstore_contract.py` |
| A2-19 | Step 2: a "where am I" line in front of each chunk | covered | `src/kg_poc/docint/chunking.py`; `tests/unit/test_docint_chunking.py` |
| A2-20 | Step 2: Contextual Retrieval claim (context line plus keyword plus re-rank), confirmed on our own files | covered | `./run.sh docs search-eval` (14 questions, with and without the line, every mode); results in `docs/search.md` |
| A2-21 | Step 2: PII redaction before the search indexes, original kept in the source store | covered | `src/kg_poc/docint/privacy/redaction.py` (masked before sections and chunks are built, original stays in the source file); `./run.sh docs redact`; `tests/unit/test_docint_protect.py` |
| A2-22 | Step 2: versioning with valid_from and valid_to, "what did the policy say in March" | covered | `src/kg_poc/docint/model.py` (valid dates); `./run.sh docs show --as-of 2026-03-15`; `tests/contracts/docstore_contract.py` |
| A2-23 | Step 3: vector search and keyword search together | covered | `src/kg_poc/docint/search/retrievers.py` VectorRetriever and KeywordRetriever; `./run.sh docs search` |
| A2-24 | Step 3: Neo4j vector index (1 to 4,096 dimensions, cosine or euclidean) with the SEARCH clause and filtering properties | covered | `src/kg_poc/adapters/neo4j_search.py`: vector index with cosine, SEARCH clause, doc_id as a filtering property; `tests/integration/test_neo4j_adapters.py` |
| A2-25 | Step 3: old vector procedure avoided, built on SEARCH from day one | covered | `src/kg_poc/adapters/neo4j_search.py` uses SEARCH for vector and full-text; no vector procedure is called |
| A2-26 | Step 3: vector compression (binary quantization default from 2026.08), tested on our data | partial | the index uses the server default (binary quantization in SHOW INDEXES) in `src/kg_poc/adapters/neo4j_search.py`; recall with and without it is not measured |
| A2-27 | Step 3: full-text (Lucene) index called directly by our code | covered | `src/kg_poc/adapters/neo4j_passages.py`; `tests/integration/test_neo4j_adapters.py` |
| A2-28 | Step 3: never add raw scores; merge ranked lists with reciprocal rank fusion, then re-rank | covered | `src/kg_poc/docint/search/retrievers.py` FusedRetriever (reciprocal rank fusion, k 60), then `src/kg_poc/docint/search/rerank.py` |
| A2-29 | Step 3: plan B, vectors in an outside store linked by id | partial | `src/kg_poc/docint/search/ports.py` ChunkBackend is the interface an outside vector store would implement; `file-vector` passage store in `src/kg_poc/composition.py`; no outside store for chunks |
| A2-30 | Step 3: embedding model name and version saved on every chunk; changing it re-embeds everything | covered | `src/kg_poc/docint/search/indexing.py` saves the model name per chunk; a different vector size rebuilds the index (`tests/integration/test_neo4j_adapters.py`) |
| A2-31 | Step 4: ontology of 8 to 15 classes and a short list of relations, each with a one-line description | covered | `src/kg_poc/docint/graph/ontology.py`; `docs/entity-graph.md` |
| A2-32 | Step 4: extraction per chunk with confidence and the exact sentence, structured output | covered | `src/kg_poc/docint/graph/extractors/rules.py` and `src/kg_poc/docint/graph/extractors/llm.py` return entity, label, confidence and the exact sentence as structured output |
| A2-33 | Step 4: a checker removes unknown labels, missing endpoints, wrong direction, empty names | covered | `src/kg_poc/docint/graph/checker.py` with a reason for everything it removes (listed by `./run.sh docs graph build`) |
| A2-34 | Step 4: survivors stored as Mention with run id and confidence, not written straight to the entity | covered | `src/kg_poc/docint/graph/model.py` Mention carries run id and confidence; `src/kg_poc/docint/graph/service.py` writes mentions, then resolution decides entities |
| A2-35 | Step 4: library lessons (schema is guidance, stop on error for important batches, builder is experimental) | partial | `src/kg_poc/docint/graph/checker.py` treats the schema as guidance and enforces it; a failed chunk is recorded and skipped, not hidden (`src/kg_poc/docint/graph/service.py`); no stop-on-error mode |
| A2-36 | Step 4: tables by rules (a column mapping per template), the model only helps with messy text columns | covered | `src/kg_poc/ingest/extract/tables.py`; `tests/unit/test_extraction.py`; sheets in part 3 |
| A2-37 | Step 4: cost control (cheap model first, cache keyed by chunk text plus prompt version) | partial | `src/kg_poc/docint/graph/cache.py` (key: chunk text, extractor, prompt version); the cheap-model-first split is a deployment note (part 9) |
| A2-38 | Step 5: layer 1 exact match after cleaning, merged automatically | covered | `src/kg_poc/docint/graph/resolution/layers.py` ExactNameLayer; "A.B.C. Ltd" and "ABC Ltd" merge with the other spelling kept as an alias |
| A2-39 | Step 5: layer 2 strong id match (tax number, email domain, contract number, employee id) | covered | `src/kg_poc/docint/graph/resolution/layers.py` StrongIdLayer (tax id, email domain; "ABC Limited" and "ABC Ltd" share GB123456789) |
| A2-40 | Step 5: layer 3 candidate pairs (fuzzy name, embedding similarity, shared neighbors) | covered | `src/kg_poc/docint/graph/resolution/layers.py` CandidatePairLayer (name likeness with compatible suffixes, shared neighbors); embedding similarity is not used |
| A2-41 | Step 5: layer 4 judge says same, different or not sure | partial | `src/kg_poc/docint/graph/resolution/layers.py` RuleJudge (same, different, unsure) with a judge interface; no model judge is included |
| A2-42 | Step 5: layer 5 not sure goes to a review queue with two records side by side | covered | `src/kg_poc/docint/graph/report.py` review_table shows both records side by side; `./run.sh docs graph review`, `graph decide` |
| A2-43 | Step 5: never destroy information: SAME_AS link plus an alias list, a wrong merge is undone in one step | covered | `src/kg_poc/docint/graph/service.py` decide and undo; no node is ever deleted; `tests/unit/test_docint_graph.py` |
| A2-44 | Step 5: references like "as per Policy 4.2" or "see Annex B" become REFERS_TO links | covered | `src/kg_poc/docint/graph/refs.py` RegexReferenceLinker; version chosen by the referencing document date; unresolved references reported |
| A2-45 | Step 5: conflicts keep both facts with source and valid dates; the answer picks the newest or shows both | covered | `src/kg_poc/docint/qa/conflicts.py` (newest first, with dates), `--as-of` picks the valid version; `tests/unit/test_docint_qa.py` |
| A2-46 | Step 6: lexical graph (Document, Section, Chunk, Table, Figure, form) and entity graph (Entity, Mention, Community) | covered | `src/kg_poc/adapters/neo4j_docint.py` (lexical graph); `src/kg_poc/adapters/neo4j_entities.py` (Entity, Mention); `src/kg_poc/adapters/neo4j_communities.py` (Community) |
| A2-47 | Step 6: node properties (Document id, path, type, version, valid_from, valid_to, hash; Chunk text, embedding, embedding_model, page, box; Entity name, aliases, type, confidence; Mention run_id, confidence, evidence_text; Community level, summary) | partial | Document, Section, Chunk, Table, Figure, Form (with embedding and embedding_model) in `src/kg_poc/adapters/neo4j_docint.py` and `src/kg_poc/adapters/neo4j_search.py`; Entity and Mention in `src/kg_poc/adapters/neo4j_entities.py`; Community in part 8 |
| A2-48 | Step 6: relationships HAS_SECTION, HAS_CHUNK, NEXT, HAS_MENTION, OF, RELATED_TO, SAME_AS, REFERS_TO, IN_COMMUNITY | covered | `src/kg_poc/adapters/neo4j_docint.py` (HAS_SECTION, HAS_CHUNK, NEXT, SUMMARIZES), `src/kg_poc/adapters/neo4j_entities.py` (HAS_MENTION, RESOLVES_TO, RELATED_TO, SAME_AS, REFERS_TO), `src/kg_poc/adapters/neo4j_communities.py` (IN_COMMUNITY); the article calls the mention link OF and this POC names it RESOLVES_TO |
| A2-49 | Step 6: constraints doc_id, chunk_id, entity_id (uniqueness works in Community) | covered | `src/kg_poc/adapters/neo4j_docint.py` (doc_id, chunk_id and the other uniqueness constraints); `tests/integration/test_neo4j_adapters.py` |
| A2-50 | Step 6: vector index chunk_vec, full-text indexes chunk_text and entity_names | covered | chunk_vec in `src/kg_poc/adapters/neo4j_search.py`, chunk_text in `src/kg_poc/adapters/neo4j_docint.py`, entity_names in `src/kg_poc/adapters/neo4j_entities.py` |
| A2-51 | Step 6: edition note (existence constraints are Enterprise only) | covered | `src/kg_poc/docint/integrity.py` (existence rules as a check on Community); `tests/integration/test_neo4j_adapters.py` |
| A2-52 | Habit: facts are relationships with evidence, a fact with no source is not allowed in | covered | graph-integrity gate in `src/kg_poc/release/checks.py`; `src/kg_poc/docint/graph/integrity.py` for the entity graph (`./run.sh docs graph check`) |
| A2-53 | Habit: keep big text out of entity nodes | covered | `src/kg_poc/docint/graph/checker.py` refuses names over 80 characters; the text stays in the chunk |
| A2-54 | Habit: avoid super nodes (limit when walking) | covered | `src/kg_poc/docint/qa/graph_walk.py` (fan-out limit of 25, cut reported); `tests/unit/test_docint_qa.py` |
| A2-55 | Habit: one RELATED_TO with a type property, real relationship types only for the core ones | covered | `src/kg_poc/docint/graph/ontology.py` RELATED_TO with a type from a short list; real types only for the six core relations |
| A2-56 | Habit: MERGE on the id so a re-run never duplicates | covered | `src/kg_poc/adapters/neo4j_graph.py`; `tests/integration/test_neo4j_adapters.py` |
| A2-57 | Step 7 router path: simple fact, hybrid search then re-rank | covered | `src/kg_poc/docint/qa/handlers.py` (`SimpleFactHandler`); `tests/unit/test_docint_qa.py` |
| A2-58 | Step 7 router path: needs links, hybrid search then a short graph walk | covered | `src/kg_poc/docint/qa/handlers.py` (`LinkedHandler`); `tests/unit/test_docint_qa.py` |
| A2-59 | Step 7 router path: counting, listing, filtering, text-to-Cypher on a read-only view | covered | `src/kg_poc/docint/qa/cypher.py` (`CountingHandler`); `tests/unit/test_docint_qa.py`, `tests/integration/test_neo4j_adapters.py` |
| A2-60 | Step 7 router path: big picture, community summaries | covered | `src/kg_poc/docint/graph/communities/service.py` (`StoredCommunities`), `src/kg_poc/docint/qa/handlers.py` (`BigPictureHandler`); `./run.sh docs ask "Give me the big picture across all contracts"`; `docs/communities.md`; `tests/unit/test_docint_communities.py` |
| A2-61 | Step 7 router path: numbers in a sheet, query the table directly | covered | `src/kg_poc/docint/qa/handlers.py` (`SheetHandler` reads the stored table); `./run.sh docs ask "What is the unit price of Widget-X?"`; `tests/unit/test_docint_qa.py` |
| A2-62 | Recipe 1 to 3: turn the question into a search with filters, vector plus keyword with fusion, walk the graph one or two steps | covered | `src/kg_poc/docint/qa/handlers.py`, `src/kg_poc/docint/search/service.py` (filters, fusion), `src/kg_poc/docint/qa/graph_walk.py` (one or two steps); `tests/unit/test_docint_qa.py` |
| A2-63 | Recipe 4: remove anything the user cannot see before the model reads | external | Covered in a separate access-control article and POC |
| A2-64 | Recipe 5 to 6: re-rank, small clean evidence set with ids, the model cites ids, claims without support removed or flagged | covered | `src/kg_poc/docint/qa/writer.py` (ids on every claim, `ClaimChecker` removes unsupported claims), `src/kg_poc/docint/search/rerank.py`; `tests/unit/test_docint_qa.py` |
| A2-65 | GraphRAG library notes: the retriever kinds (vector, vector plus graph, hybrid, hybrid plus graph, text-to-Cypher, tool-choosing) | covered | `src/kg_poc/docint/qa/handlers.py`, `src/kg_poc/docint/qa/cypher.py`: vector, hybrid, hybrid plus graph, text-to-Cypher, and a rule router instead of a tool-choosing agent; `docs/answers.md` |
| A2-66 | Text-to-Cypher guard: read-only user, time limit, row limit, allow-list, retry once with the error | covered | `src/kg_poc/docint/qa/cypher.py` (allow-list, limits, one retry), `src/kg_poc/adapters/neo4j_readonly.py` (read access; Community has no read-only user, the read mode is enforced per query); `tests/integration/test_neo4j_adapters.py` |
| A2-67 | Fixed fallback message and filter fields planned up front | covered | `src/kg_poc/docint/qa/policy.py` (fixed decline text and next step), `src/kg_poc/docint/search/model.py` (`SearchFilter`); `tests/unit/test_docint_qa.py` |
| A2-68 | Big-picture questions with communities (Leiden), refreshed on a schedule | partial | `src/kg_poc/docint/graph/communities/detect.py` (`LouvainDetector`, not Leiden), `src/kg_poc/docint/graph/communities/summarize.py`; `./run.sh docs graph communities --refresh` is the command to put on a schedule; `docs/communities.md` |
| A2-69 | Light options (LazyGraphRAG, LightRAG, HippoRAG) and answer checks (Self-RAG, CRAG), Lost in the Middle | doc-only | each method is mapped to a POC behavior or marked a pilot test in `docs/infrastructure.md` |
| A2-70 | Answer screen: answer first with a rung label | covered | `src/kg_poc/docint/qa/render.py` (rung label first); `./run.sh docs ask`; `tests/unit/test_docint_qa.py` |
| A2-71 | Answer screen: every claim carries a citation that opens the page, with the highlighted box and page image | partial | `docs/walkthrough.md` highlights the evidence lines; boxes in part 2 |
| A2-72 | Answer screen: related items labeled as related | covered | `src/kg_poc/docint/qa/render.py` ("Related, not an answer"); `tests/unit/test_docint_qa.py` |
| A2-73 | Answer screen: one tap reports a wrong or missing answer into the gap log | covered | `src/kg_poc/docint/ops/feedback.py`; `./run.sh docs report ANSWER_ID NOTE`; `tests/unit/test_docint_operate.py` (the answer screen itself is not built) |
| A2-74 | Answer screen: ask an owner and request access, never revealing a restricted file | partial | `./run.sh ask` shows the missing context today; ask an owner in part 7; request access is covered in a separate access-control article and POC |
| A2-75 | Testing level 1: reading, a set of real files across all types with hand-checked output | covered | a set of real file shapes across all types with hand-checked output: `tests/unit/test_docint_samples.py`, `tests/unit/test_docint_office_readers.py`, `tests/unit/test_docint_pdf.py` |
| A2-76 | Testing level 2: building the graph, sample 200 extracted facts and mark right or wrong, precision per class | partial | `src/kg_poc/docint/graph/evaluation.py`, `data/docint/gold/entities.json`, `./run.sh docs graph eval` (84 marked mentions, not 200) |
| A2-77 | Testing level 3: answering, a golden set with no-answer questions, faithfulness, context precision, context recall, answer relevance | covered | `src/kg_poc/docint/ops/quality.py`, `data/docint/gold/answers.json` (includes no-answer questions), `src/kg_poc/release/checks.py`; `./run.sh docs quality` |
| A2-78 | Rule: no change to prompt, model, chunk size or embedding goes live without a golden-set run, compared with the last good run | covered | `src/kg_poc/docint/ops/regression.py`; `./run.sh docs compare --accept`; `src/kg_poc/release/manager.py` (gates and rollback); `tests/unit/test_docint_operate.py` |
| A2-79 | Rule: security tests are pass or fail | external | Covered in a separate access-control article and POC |
| A2-80 | Rule: a daily canary set in production | covered | `src/kg_poc/docint/ops/canary.py`, `data/docint/gold/answers.json` (canary flags); `./run.sh docs canary` (exit code for a scheduler); `tests/unit/test_docint_operate.py` |
| A2-81 | Watch: parse failures by file type and files stuck in review | covered | `src/kg_poc/docint/ops/metrics.py` (failures by file type, files in review); `./run.sh docs metrics` |
| A2-82 | Watch: freshness (time from change to answer) | covered | `src/kg_poc/docint/ops/metrics.py` (days since the last ingest); `./run.sh docs metrics` |
| A2-83 | Watch: share answered, partial, declined, thumbs-up rate | covered | `src/kg_poc/docint/ops/metrics.py` (answered, partial, declined, thumbs-up rate); `./run.sh docs metrics` |
| A2-84 | Watch: cost per 1,000 pages and per question | covered | `src/kg_poc/docint/ops/metrics.py` (`COST_PER_CPU_HOUR` is an assumed rate); `./run.sh docs metrics` |
| A2-85 | Watch: 95th percentile answer time | covered | `src/kg_poc/docint/ops/metrics.py` (nearest-rank p95 over recorded answer times) |
| A2-86 | Watch: graph health (duplicate-looking entities, super nodes, entities with no evidence) | covered | `src/kg_poc/docint/ops/metrics.py` (duplicate-looking entities, super nodes, entities with no mention, integrity problems) |
| A2-87 | Infrastructure: graph, vector and keyword in one Neo4j; Enterprise features | doc-only | one Neo4j for graph, vector and keyword, and what Community lacks: `docs/infrastructure.md` |
| A2-88 | Infrastructure: source file store with versioning, job queue and workers, run records database, model gateway, workflow tool that can retry and resume | doc-only | the pieces around the database and the POC equivalent of each: `docs/infrastructure.md` |
| A2-89 | Scaling: ingest is bulk (add workers), answering is small (add replicas), batch writes with MERGE, rebuild communities nightly | doc-only | ingest is bulk, answering is small, batch writes, nightly communities: `docs/infrastructure.md` |
| A2-90 | Cost: where the money goes, ways to cut it, no price lists available | doc-only | where the money goes and ways to cut it, no price lists (marked unverified): `docs/infrastructure.md`; measured cost in `./run.sh docs metrics` |
| A2-91 | Backups and recovery: database backups and kept extraction results so a rebuild needs no new model calls | covered | `./run.sh backup`; `src/kg_poc/docint/graph/cache.py` keeps model extraction results on disk so a rebuild makes no new calls |
| A2-92 | Rollout phase 0 to 4 with Gate 1 to Gate 4, distinct from the six release gates | doc-only | phases 0 to 4 with gates 0 to 4, mapped to commands and distinct from the six release gates: `docs/rollout.md` |
| A2-D01 | Open decision 1: Neo4j edition and hosting | doc-only | decision 1 in the register of `docs/rollout.md`, with what the POC assumes today |
| A2-D02 | Open decision 2: may document text go to an outside model provider | doc-only | decision 2 in the register of `docs/rollout.md`, with what the POC assumes today |
| A2-D03 | Open decision 3: pilot scope | doc-only | decision 3 in the register of `docs/rollout.md`, with what the POC assumes today |
| A2-D04 | Open decision 4: where files and permissions live today | doc-only | decision 4 in the register of `docs/rollout.md`, with what the POC assumes today |
| A2-D05 | Open decision 5: who owns the ontology | doc-only | decision 5 in the register of `docs/rollout.md`, with what the POC assumes today |
| A2-D06 | Open decision 6: who reviews the merge queue and gap log weekly | doc-only | decision 6 in the register of `docs/rollout.md`, with what the POC assumes today |
| A2-D07 | Open decision 7: golden question set owner | doc-only | decision 7 in the register of `docs/rollout.md`, with what the POC assumes today |
| A2-D08 | Open decision 8: how people ask (chat, API, both) | doc-only | decision 8 in the register of `docs/rollout.md`, with what the POC assumes today |
| A2-D09 | Open decision 9: languages | doc-only | decision 9 in the register of `docs/rollout.md`, with what the POC assumes today |
| A2-D10 | Open decision 10: personal data rules | doc-only | decision 10 in the register of `docs/rollout.md`, with what the POC assumes today |
| A2-D11 | Open decision 11: success targets and sign-off | doc-only | decision 11 in the register of `docs/rollout.md`, with what the POC assumes today |
| A2-D12 | Open decision 12: budget and dates | doc-only | decision 12 in the register of `docs/rollout.md`, with what the POC assumes today |
| A2-D13 | Open decision 13: first users and numbers | doc-only | decision 13 in the register of `docs/rollout.md`, with what the POC assumes today |
| A2-D14 | Open decision 14: what stays out of version 1 | doc-only | decision 14 in the register of `docs/rollout.md`, with what the POC assumes today |
| A2-D15 | Open decision 15: keeping and deleting rules | doc-only | decision 15 in the register of `docs/rollout.md`, with what the POC assumes today |
| A2-D16 | Open decision 16: who answers "ask an owner" | doc-only | decision 16 in the register of `docs/rollout.md`, with what the POC assumes today |
| A2-D17 | Open decision 17: what we can reuse | doc-only | decision 17 in the register of `docs/rollout.md`, with what the POC assumes today |

## Document type support

The full matrix, with the reader, library and test for every type, is in [document-types.md](document-types.md). In
short: text, Markdown, CSV, TSV, JSON, XML, HTML, RTF, DOCX, PPTX, XLSX, ODT, EPUB, PDF (text, tables, pictures, scanned
pages, forms, headers and footers), images and ZIP are read, and equations come through in DOCX, PPTX, HTML and
Markdown. Legacy DOC, XLS and PPT are converted first when textutil (macOS) or LibreOffice is installed, and go to
review with a hint when neither is. Handwriting, vector charts, PDF equations and ruled-only tables are not read.

## Scope notes

- English only in version 1. Other languages, writing changes back to source systems and live web data are not in
  version 1, as the first article says.
- Costs, price lists and Neo4j's access-control options per edition could not be confirmed in the articles and are not
  claimed here.
- The POC runs on Neo4j Community, so existence constraints (Enterprise only) are replaced by a check that runs at
  release time (`./run.sh docs check` and the release gates).
