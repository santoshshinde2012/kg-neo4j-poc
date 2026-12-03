# Stage checklist

**In:** the seven stages of the architecture and the box in each. **Out:** one row per box, with the code, command and test that show it.

Previous: [the docs index](README.md). Next: [the flow guides](flow/README.md).

The architecture has seven stages. This table has one row for every box in the figure below, in the same
order and with the same names, and a test checks that the two match. Each row names the code, the command and the
test that show the box. Status is `covered` or `partial`; the note says what is not verifiable here or not built. Each stage has a step-by-step guide with a real input and output for every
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
| 2 Intake | Capture ACL | covered | `src/kg_poc/docint/acl.py` | `./run.sh docs ingest data/docint/types` | `tests/unit/test_docint_protect.py` | Kept as metadata at intake; `docint/access.py` enforces it on every question (`tests/unit/test_access_control.py`) |
| 3 Content extraction | Text and layout | covered | `src/kg_poc/docint/pdf/text.py`, `src/kg_poc/docint/pdf/furniture.py` | `./run.sh docs ingest data/docint/types` | `tests/unit/test_docint_pdf.py` | - |
| 3 Content extraction | Equations | partial | `src/kg_poc/docint/readers/docx.py`, `src/kg_poc/docint/readers/html.py`, `src/kg_poc/docint/readers/pptx.py`, `src/kg_poc/docint/readers/markdown.py` | `./run.sh docs ingest data/docint/types` | `tests/unit/test_docint_stages.py` | PDF equations are not extracted |
| 3 Content extraction | Forms | covered | `src/kg_poc/docint/pdf/forms.py` | `./run.sh docs ingest data/docint/types` | `tests/unit/test_docint_pdf.py` | - |
| 3 Content extraction | Images | covered | `src/kg_poc/docint/pictures.py` | `./run.sh docs ingest data/docint/types` | `tests/unit/test_docint_pdf.py` | - |
| 3 Content extraction | Charts | covered | `src/kg_poc/docint/charts/chain.py` | `./run.sh docs ingest data/docint/types` | `tests/unit/test_docint_pdf.py` | Vector charts are not read |
| 3 Content extraction | OCR | covered | `src/kg_poc/docint/ocr/ports.py` | `./run.sh docs ingest data/docint/types` | `tests/unit/test_docint_pdf.py` | Apple Vision on macOS; Tesseract absent here; handwriting unverified |
| 3 Content extraction | Tables | covered | `src/kg_poc/docint/pdf/tables.py` | `./run.sh docs ingest data/docint/types` | `tests/unit/test_docint_pdf.py` | Ruled-only tables are not detected |
| 4 Understanding | Vision model | covered | `src/kg_poc/adapters/docint/ollama_chart.py` | `./run.sh docs ingest data/docint/types` | `tests/unit/test_docint_pdf.py` | Ollama vision tested with a fake post only |
| 4 Understanding | Unified doc model | covered | `src/kg_poc/docint/model.py` | `./run.sh docs show --doc ACME-SUPPLY@1` | `tests/unit/test_docint_pipeline.py` | - |
| 4 Understanding | Chunking | covered | `src/kg_poc/docint/chunking.py` | `./run.sh docs show --doc ACME-SUPPLY@1` | `tests/unit/test_docint_chunking.py` | - |
| 4 Understanding | PII redaction | covered | `src/kg_poc/docint/privacy/redaction.py`, `src/kg_poc/adapters/docint/spacy_names.py` | `./run.sh docs redact "Call Asha Rao on 98765 43210"` | `tests/unit/test_docint_protect.py` | Names need the local models (`tests/unit/test_local_models.py`); without them patterns only |
| 5 Graph building | Ontology | covered | `src/kg_poc/docint/graph/checker.py` | `./run.sh docs graph build` | `tests/unit/test_docint_graph.py` | - |
| 5 Graph building | Entities and relations | covered | `src/kg_poc/docint/graph/extractors/rules.py` | `./run.sh docs graph build` | `tests/unit/test_docint_graph.py` | Rule-based extractor; LLM extractor tested with a fake post only |
| 5 Graph building | Entity resolution | covered | `src/kg_poc/docint/graph/resolution/layers.py` | `./run.sh docs graph review` | `tests/unit/test_docint_graph.py` | - |
| 5 Graph building | Communities and reports | covered | `src/kg_poc/docint/graph/communities/service.py` | `./run.sh docs graph communities` | `tests/unit/test_docint_communities.py` | Leiden through Neo4j GDS; Louvain in pure Python is the offline fallback |
| 6 Knowledge stores | Knowledge graph | covered | `src/kg_poc/adapters/neo4j_entities.py` | `./run.sh docs graph build` | `tests/integration/test_neo4j_adapters.py` | - |
| 6 Knowledge stores | Vector index | covered | `src/kg_poc/adapters/docint/sentence_embedder.py`, `src/kg_poc/docint/search/embedding.py` | `./run.sh docs index` | `tests/unit/test_local_models.py` | Offline fallback (hashing) matches words, not meaning |
| 6 Knowledge stores | Provenance and versions | covered | `src/kg_poc/adapters/neo4j_docint.py` | `./run.sh docs show` | `tests/integration/test_neo4j_adapters.py` | - |
| 6 Knowledge stores | Keyword index | covered | `src/kg_poc/docint/search/retrievers.py` | `./run.sh docs search "payment terms" --mode keyword` | `tests/unit/test_docint_search.py` | - |
| 7 Use and operate | Hybrid retrieval | covered | `src/kg_poc/docint/search/service.py` | `./run.sh docs search "payment terms" --mode hybrid` | `tests/unit/test_docint_search.py` | - |
| 7 Use and operate | LLM answers with citations | covered | `src/kg_poc/docint/qa/service.py` | `./run.sh docs ask "What are the payment terms?"` | `tests/unit/test_docint_qa.py` | Ollama writer tested with a fake post only |
| 7 Use and operate | Business users | partial | `src/kg_poc/docint/ops/feedback.py` | `./run.sh docs feedback` | `tests/unit/test_docint_operate.py` | Command line and HTTP API (`./run.sh api`); no web screen |
| 7 Use and operate | Monitoring and re-ingest | covered | `src/kg_poc/docint/ops/metrics.py`, `src/kg_poc/docint/ops/reingest.py` | `./run.sh docs reingest --dry-run` | `tests/unit/test_docint_stages.py` | - |

## Scope notes

- English only. Other languages, writing changes back to source systems and live web data are not covered.
- Costs and price lists are not claimed. `./run.sh docs metrics` reports a rate that compares runs on one machine.
- The POC runs on Neo4j Community, so existence constraints (Enterprise only) are replaced by a check that runs at
  release time (`./run.sh docs check` and the release gates).
- Access control is built here: the access rules copied at intake are enforced on every question ([protection](protection.md)).
  The seven steps of the production design are mapped to these stages in [design-mapping.md](design-mapping.md).
- The full list of file types, with the reader, library and test for each, is in [document-types.md](document-types.md).

**In the graph.** Not applicable: this page maps boxes to code, commands and tests and does not touch the graph. The views of the graph are indexed in [graph-views.md](graph-views.md).
