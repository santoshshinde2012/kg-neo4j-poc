# Neo4j knowledge graph: challenges and POC coverage

The current challenges and best practices for each part of a Neo4j knowledge graph, as of December 2026, with a source
for each. Every challenge is checked against this proof of concept: **covered**, **partial**, **gap**, or **out of
scope** (Enterprise or Aura only, or work for a production deployment rather than a local POC).

Contents: [result in brief](#result-in-brief) ·
[ingestion](#a-ingestion-and-parsing) · [chunking](#b-chunking-and-lexical-graph) ·
[extraction](#c-llm-extraction-and-schema-design) · [entity resolution](#d-entity-resolution) ·
[embeddings](#e-embeddings-and-vector-indexes) · [retrieval](#f-retrieval) ·
[grounding](#g-grounding-citations-and-hallucination-control) · [access control](#h-access-control) ·
[updates](#i-incremental-updates-deletes-versioning-and-freshness) · [evaluation](#j-evaluation) ·
[security](#k-security-prompt-injection-and-pii) · [performance](#l-performance-and-scale) ·
[operations](#m-operations-backup-upgrades-monitoring) · [observability](#n-observability-and-cost) ·
[what is new](#whats-really-new-in-knowledge-graphs-2025-2026) · [remaining gaps](#remaining-gaps) ·
[key sources](#key-sources)

## Result in brief

Most of the list is covered. The gaps a local POC can close are closed in small changes (see the CHANGELOG): batched
vector writes, server-side transaction limits, request ids with an access log, and a dependency vulnerability audit.
What is left is mostly Enterprise-only (database roles, online backup, the Prometheus endpoint, the native `VECTOR`
type) or needs a language model as a judge or a production deployment.

## (a) Ingestion and parsing

| Challenge | Best practice (2025-2026) | Source | POC status | Evidence |
|---|---|---|---|---|
| Layout, tables and reading order are lost in plain text extraction | Use a layout-aware parser such as Docling, keep tables and sections as structure, and benchmark on your own documents | https://arxiv.org/abs/2501.17887 | partial | Readers keep sections, tables, lists, footnotes, equations and captions (`examples/one-pdf/queries/trace-*.cypher`). The parser is rule-based, not a vision-language model |
| OCR errors flow into retrieval and answers | Measure OCR quality. Vision-language parsers (PaddleOCR-VL, the OmniDocBench leaders) beat classic OCR on hard pages | https://arxiv.org/abs/2412.02592 | partial | The OCR port returns a confidence per line (`src/kg_poc/docint/ocr/ports.py`). No quality score per page |
| Visually rich documents (charts, scans) | Retrieve from page images as well as text (VDocRAG) | https://openaccess.thecvf.com/content/CVPR2025/papers/Tanaka_VDocRAG_Retrieval-Augmented_Generation_over_Visually-Rich_Documents_CVPR_2025_paper.pdf | gap | Text-first pipeline, which is enough for the sample corpus |
| Damaged or hostile files | Scan files on intake, hold what fails, keep a review queue | https://cheatsheetseries.owasp.org/cheatsheets/RAG_Security_Cheat_Sheet.html | covered | Malware check (`KG_MALWARE_SCANNER`), a review queue for damaged files, `docs ingest-report` |

## (b) Chunking and lexical graph

| Challenge | Best practice (2025-2026) | Source | POC status | Evidence |
|---|---|---|---|---|
| A chunk loses the context it came from | Contextual retrieval: add a short context to each chunk before embedding it (35% fewer failed retrievals, 49% with BM25) | https://www.anthropic.com/research/contextual-retrieval | partial | Each chunk gets a "where am I" line with the document title, section path and page (`src/kg_poc/docint/chunking.py`). No model-written context |
| Fixed-size chunks split meaning | Chunk by structure. Late chunking embeds the whole document first | https://arxiv.org/abs/2409.04701 | covered | Chunks follow sections and blocks; tables and lists are never cut |
| Answers cannot be traced back to the page | Keep Document, Section and Chunk nodes with positions (the lexical graph pattern) | https://neo4j.com/docs/neo4j-graphrag-python/current/user_guide_kg_builder.html | covered | Lexical graph with provenance (`view-citation-path.cypher`) |

## (c) LLM extraction and schema design

| Challenge | Best practice (2025-2026) | Source | POC status | Evidence |
|---|---|---|---|---|
| Schema-free extraction makes noisy, inconsistent graphs | Give the extractor a schema (node and relation types, allowed patterns) and validate its output | https://neo4j.com/blog/developer/unstructured-text-to-knowledge-graph/ | covered | A fixed ontology with validation rules (`schema-*.cypher`) |
| Extraction hallucinates or leaves facts out | Measure both, and keep a pointer from every fact to its source chunk | https://arxiv.org/abs/2502.05239 | covered | Entities link to the chunks they came from (`view-entities-in-chunks.cypher`); `docs graph eval` has a minimum score |
| Extraction is the main indexing cost | Graph extraction is about 75% of GraphRAG indexing cost. Use a small model first, cache, or build lazily | https://microsoft.github.io/graphrag/index/methods/ | covered | Local models or offline rules (`KG_MODELS`), no paid model by default, and a spend cap (`KG_SPEND_CAP`) |
| The KG builder in neo4j-graphrag is still experimental | Pin the version and keep it behind your own interface | https://pypi.org/project/neo4j-graphrag/ | out of scope | The POC has its own pipeline behind ports |

## (d) Entity resolution

| Challenge | Best practice (2025-2026) | Source | POC status | Evidence |
|---|---|---|---|---|
| The same thing appears under many names | Normalize names, then match by fuzzy or embedding similarity per label, and keep merges reversible | https://neo4j.com/labs/agent-memory/explanation/resolution-deduplication/ | covered | A resolver plus `SAME_AS` links (`same-as.cypher`), so the source nodes are kept |
| Default resolvers merge only an exact label and name | Add fuzzy or model-based resolvers on purpose | https://neo4j.com/docs/neo4j-graphrag-python/current/user_guide_kg_builder.html | covered | Rules that tell close product codes apart |
| A wrong merge spreads | Keep a review step and an evaluation set for merges | https://arxiv.org/abs/2510.20345 | partial | Golden graph tests; no human review queue for merges |

## (e) Embeddings and vector indexes

| Challenge | Best practice (2025-2026) | Source | POC status | Evidence |
|---|---|---|---|---|
| Changing the model changes the dimensions | Neo4j has no ALTER for a vector index: drop it, create it again and re-embed. Store the model name with each vector | https://neo4j.com/labs/agent-memory/how-to/migrate-embedding-model/ | covered | `ensure_index` drops and recreates; the query embedding uses the model of the index |
| Filtering after a vector search loses results | Cypher 25 `SEARCH` with `WHERE` filters inside the index (2026.01 and later) | https://neo4j.com/blog/developer/vector-search-with-filters-in-neo4j-v2026-01-preview/ | covered | `chunk_vec` is created `WITH [c.doc_id]` and the query filters on `doc_id IN` |
| Vector search alone misses exact terms | Hybrid: full-text plus vector, fused (RRF or linear), then reranked | https://neo4j.com/blog/developer/hybrid-retrieval-graphrag-python-package/ | covered | Keyword, vector, hybrid and rerank modes; `docs search-eval` |
| Quantization trades recall for memory | `vector.quantization.type` (none, scalar or binary) since 2026.06. Measure recall before and after | https://neo4j.com/docs/cypher-manual/25/indexes/semantic-indexes/vector-indexes/ | gap | No recall measured with and without quantization |
| Native `VECTOR` type | Needs block format (Enterprise or Aura); Community indexes `LIST` properties | https://neo4j.com/docs/cypher-manual/25/indexes/semantic-indexes/vector-indexes/ | out of scope | Community edition stores `LIST` embeddings |
| One large write transaction for every embedding | Write in batches of about 1,000 to 10,000 rows per transaction | https://neo4j.com/docs/data-ingestion-guide/best-practices/transactional-and-concurrent-cypher-ingestion/ | covered | `STORE_BATCH` is 1,000 in `src/kg_poc/adapters/neo4j_search.py` |

## (f) Retrieval

| Challenge | Best practice (2025-2026) | Source | POC status | Evidence |
|---|---|---|---|---|
| Whole-collection questions | Community summaries (Leiden). Dynamic community selection uses 77% fewer tokens; LazyGraphRAG summarizes at question time | https://www.microsoft.com/en-us/research/blog/graphrag-improving-global-search-via-dynamic-community-selection/ | covered | GDS Leiden communities and reports (`docs graph communities`) |
| Mixing local and global search | DRIFT search starts global and drills into local | https://www.microsoft.com/en-us/research/blog/introducing-drift-search-combining-global-and-local-search-methods-to-improve-quality-and-efficiency/ | out of scope | Needs many model calls per question; the default POC uses no large model |
| Text-to-Cypher can write or run away | Read-only connection, timeout, row limit, allow-list or templates | https://neo4j.com/blog/developer/production-proofing-cypher-mcp-server/ | covered | Template planner only: read routing, a 5 s timeout and 100 rows (`src/kg_poc/docint/qa/cypher.py`) |
| Multi-hop questions | Expand from seed chunks through entities (graph expansion, personalized PageRank as in HippoRAG 2) | https://arxiv.org/html/2502.14802 | covered | Retrieval expansion (`retrieval-expansion.cypher`); a router picks graph, table or text |
| Graph retrieval is not always better | GraphRAG-Bench (ICLR 2026): graphs help reasoning and summaries, plain RAG ties or wins on simple facts. Route by question type | https://arxiv.org/abs/2506.05690 | covered | A question router and `docs ask-eval` per question type |

## (g) Grounding, citations and hallucination control

| Challenge | Best practice (2025-2026) | Source | POC status | Evidence |
|---|---|---|---|---|
| A correct answer may not be supported by its source | Check faithfulness apart from correctness, and check each citation | https://dl.acm.org/doi/10.1145/3731120.3744592 | covered | A support check: each claim quotes its evidence, otherwise the answer is "could not find" (`src/kg_poc/answering/support.py`) |
| Citations point to the wrong passage | Score citations (CiteEval, CiteCheck) | https://arxiv.org/abs/2506.01829 | partial | Quoted evidence is checked against the chunk; no separate citation score |
| Refusing beats guessing | Return "not found" with what was searched | https://arxiv.org/html/2504.14891 | covered | A user without rights gets "could not find" and the searched sources |

## (h) Access control

| Challenge | Best practice (2025-2026) | Source | POC status | Evidence |
|---|---|---|---|---|
| Retrieval must respect document rights | Filter by permission before the model sees the text, deny by default | https://aws.amazon.com/blogs/security/authorizing-access-to-data-with-rag-implementations/ | covered | Deny-by-default access list per document, groups from a Keycloak sign-in, filtered inside the vector index |
| Database-level enforcement | Property-based access control and roles are Enterprise; Community has one administrator | https://neo4j.com/docs/operations-manual/current/authentication-authorization/property-based-access-control/ | partial | Enforced in the application; direct Bolt or Browser access bypasses it (documented in [Sign-in](../sign-in.md)) |
| Rights change after indexing | Read membership live or with a short TTL, and refresh access lists from the source | https://docs.fga.dev/modeling/agents/rag-authorization | covered | `KG_MEMBERSHIP=live`, `docs acl-refresh --check` |
| Read-only role for the answering path | Separate reader and publisher roles | https://neo4j.com/docs/operations-manual/current/authentication-authorization/built-in-roles/ | out of scope | Enterprise only; read routing and guarded queries instead |

## (i) Incremental updates, deletes, versioning and freshness

| Challenge | Best practice (2025-2026) | Source | POC status | Evidence |
|---|---|---|---|---|
| Rebuilding everything on each change | Incremental `graphrag update`; LightRAG merges new subgraphs | https://arxiv.org/abs/2410.05779 | covered | Re-ingest by content hash; communities refreshed on demand |
| Deletes leave orphan entities | Delete the document, its chunks, and entities no longer mentioned | https://github.com/HKUDS/LightRAG/pull/4495 | covered | `docs delete` with clean-up |
| Answer as of a date | Version documents with valid-from and valid-to (bi-temporal, as in Graphiti) | https://arxiv.org/abs/2501.13956 | covered | Versions and `as_of` on ask and search (`view-versions.cypher`) |
| Stale facts | Watch freshness and run a canary | https://neo4j.com/developer/genai-ecosystem/llm-graph-builder-features/ | covered | `docs canary`, `docs metrics`, `docs gaps` |

## (j) Evaluation

| Challenge | Best practice (2025-2026) | Source | POC status | Evidence |
|---|---|---|---|---|
| No ground truth | Golden question sets per question type, run on every change | https://graphrag-bench.github.io/ | covered | `docs ask-eval`, `docs search-eval`, `docs graph eval` with a floor |
| Faithfulness and context metrics | RAGAS-style judge scores (faithfulness, context precision and recall) | https://docs.databricks.com/aws/en/mlflow3/genai/eval-monitor/third-party-scorers/ragas.md | gap | Rule-based scorers only |
| Is the graph worth it | Compare against plain RAG on the same questions | https://dl.acm.org/doi/pdf/10.1145/3770855.3817575 | partial | Search modes are compared; no graph-off answer baseline |

## (k) Security: prompt injection and PII

| Challenge | Best practice (2025-2026) | Source | POC status | Evidence |
|---|---|---|---|---|
| Indirect prompt injection in documents | Treat retrieved text as data, screen it for instructions, never let it widen access (OWASP LLM01) | https://genai.owasp.org/llmrisk/llm01-prompt-injection/ | covered | `src/kg_poc/docint/safety/injection.py`; a planted note cannot widen access (tested) |
| Poisoned vectors and embeddings | Permission-aware stores and provenance (OWASP LLM08, RAGPoison) | https://labs.snyk.io/resources/ragpoison-prompt-injection/ | covered | Access lists in the index and provenance per chunk |
| PII in chunks and answers | Detect and mask before indexing (Presidio or NER), and measure misses | https://github.com/microsoft/presidio/blob/main/docs/faq.md | covered | `src/kg_poc/docint/privacy/redaction.py` (`KG_PII`) |
| Cypher injection | Parameters only, never string-built queries | https://neo4j.com/docs/mcp/current/security/ | covered | A unit test fails on any f-string or concatenated Cypher |
| Logs leak tokens or questions | Log ids and durations, never secrets | https://cheatsheetseries.owasp.org/cheatsheets/RAG_Security_Cheat_Sheet.html | covered | The API access line has no token, body or question (tested) |

## (l) Performance and scale

| Challenge | Best practice (2025-2026) | Source | POC status | Evidence |
|---|---|---|---|---|
| Slow `MERGE` without constraints | A uniqueness constraint on every `MERGE` key, `UNWIND` batches | https://neo4j.com/docs/data-ingestion-guide/best-practices/schema-and-indexes/ | covered | Constraints on all labels; `UNWIND` and `MERGE` writes |
| A runaway query fills the heap | `db.transaction.timeout`, `db.memory.transaction.max` and `db.memory.transaction.total.max` | https://neo4j.com/docs/operations-manual/current/performance/memory-configuration/ | covered | 300 s, 256 MB per transaction, 384 MB in total (`docker-compose.yml`) |
| Plans regress | Check `PROFILE` and `EXPLAIN` for the hot queries | https://neo4j.com/docs/cypher-manual/current/planning-and-tuning/execution-plans/ | partial | Queries are saved as files; no plan regression test |
| GDS Community limits | Community GDS uses at most 4 cores | https://neo4j.com/docs/graph-data-science/current/installation/System-requirements/ | out of scope | Fine at POC size |
| Scale out | Infinigraph sharding (Enterprise, September 2025) | https://neo4j.com/press-releases/neo4j-launches-infinigraph/ | out of scope | One local instance |

## (m) Operations: backup, upgrades, monitoring

| Challenge | Best practice (2025-2026) | Source | POC status | Evidence |
|---|---|---|---|---|
| Backup on Community | Online backup is Enterprise; Community uses an offline dump | https://neo4j.com/docs/operations-manual/current/backup-restore/offline-backup/ | covered | `./run.sh backup` and `./run.sh restore`, with a drill |
| Calendar versions (2025.x, 2026.x) move fast | Pin the digest, read the changelog, upgrade with a backup. 5.26 LTS is supported to June 2028 | https://neo4j.com/docs/upgrade-migration-guide/current/version-2025-2026/ | covered | Digest-pinned 2026.10.2 and Cypher 25; upgrade path in [Operations](../operations.md) |
| Metrics endpoint | The Prometheus endpoint is Enterprise only | https://github.com/neo4j/neo4j/issues/13635 | out of scope | `./run.sh health --json` and the container log instead |
| Vulnerable dependencies | Scan the lock file on every change | https://pypi.org/project/pip-audit/ | covered | `./run.sh deps-audit` (pinned pip-audit); the images are not scanned |
| High availability and TLS | Clusters and `neo4j+s://` | https://neo4j.com/docs/operations-manual/current/backup-restore/planning/ | out of scope | Local only, on 127.0.0.1 |

## (n) Observability and cost

| Challenge | Best practice (2025-2026) | Source | POC status | Evidence |
|---|---|---|---|---|
| No link between a user report and the logs | A request id on every response and every log line | https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/retrieval.md | covered | `X-Request-ID` header, `request_id` in JSON logs, one access line per request |
| Standard traces for retrieval and model calls | OpenTelemetry GenAI spans and token metrics | https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/gen-ai-token-metrics.md | gap | No OpenTelemetry export |
| Model cost runs away | A budget cap and spend per stage | https://www.microsoft.com/en-us/research/blog/lazygraphrag-setting-a-new-standard-for-quality-and-cost/ | covered | `KG_SPEND_CAP`, `docs metrics`, the audit trail |

## What's really new in knowledge graphs (2025-2026)

| Idea | What it is | Adopted or hype | Source | Fit for this POC |
|---|---|---|---|---|
| Cypher 25 and the `SEARCH` clause | The default Cypher since 2026.02; `SEARCH` puts filtered vector search inside `MATCH` | adopted | https://neo4j.com/docs/cypher-manual/25/clauses/search/ | in use |
| Vector quantization | Scalar or binary quantization since 2026.06, binary out of preview in 2026.07 | adopted | https://github.com/neo4j/neo4j/wiki/Neo4j-2026-changelog | measure recall first |
| Native `VECTOR` type | A typed vector property (2025.10), block format only | adopted | https://neo4j.com/docs/cypher-manual/25/deprecations-additions-removals-compatibility/ | Enterprise or Aura only |
| GQL (ISO/IEC 39075:2024) | The ISO graph query language; Cypher 25 moves toward it | adopted | https://www.iso.org/standard/76120.html | nothing to do |
| Neo4j MCP server | Official server, 1.0 in November 2025, with a read-only mode and limits | adopted | https://github.com/neo4j/mcp | a good read-only agent interface |
| LazyGraphRAG | Indexing at about 0.1% of the GraphRAG cost, summaries at question time | promising, vendor-reported | https://www.microsoft.com/en-us/research/blog/lazygraphrag-setting-a-new-standard-for-quality-and-cost/ | fits the default with no large model |
| LightRAG | Two-level retrieval with incremental graph merges | adopted | https://aclanthology.org/2025.findings-emnlp.568.pdf | the incremental idea is in re-ingest by hash |
| HippoRAG 2 | Personalized PageRank over passages and entities | research, strong results | https://github.com/OSU-NLP-Group/HippoRAG/ | possible with GDS PageRank |
| PathRAG | Prune graph context to a few key paths | research | https://arxiv.org/abs/2502.14902 | low priority |
| Graphiti / Zep | A bi-temporal knowledge graph as agent memory | adopted | https://arxiv.org/abs/2501.13956 | `as_of` versions are a simpler form |
| Mem0 graph, Cognee | Graph memory for agents; the Mem0 graph variant is about 2% better overall and weaker on single and multi-hop; Cognee numbers are self-reported | partly hype | https://arxiv.org/abs/2504.19413 | not needed |
| Aura Agent | Managed agents on Aura (generally available February 2026) | vendor product | https://neo4j.com/blog/agentic-ai/neo4j-launches-aura-agent/ | Aura only |
| Infinigraph | Sharded graphs for very large data (September 2025) | vendor product | https://neo4j.com/press-releases/neo4j-launches-infinigraph/ | Enterprise only |
| "Graphs always beat vectors" | GraphRAG-Bench finds gains only on reasoning and summary questions | hype | https://proceedings.iclr.cc/paper_files/paper/2026/file/6c9e01d6cefbbf4cdd265032550e767f-Paper-Conference.pdf | the router and `docs ask-eval` guard against it |

## Remaining gaps

| Gap | Why it is open |
|---|---|
| Recall with and without vector quantization | Worth doing next: a search evaluation per quantization setting |
| Judge-scored faithfulness | RAGAS-style scores need a language model; the rule-based support check covers the POC today |
| OpenTelemetry traces and token metrics | Request ids are in place; spans are the next layer |
| Model-written chunk context and OCR quality scores | Both need a model or real OCR at ingest time |
| Database roles, online backup, Prometheus, `VECTOR` type, Infinigraph | Enterprise or Aura only; the application enforces access instead |
| High availability, TLS and image scanning | Production deployment work, outside a local POC |

## Key sources

- Vector indexes (Cypher 25): https://neo4j.com/docs/cypher-manual/25/indexes/semantic-indexes/vector-indexes/
- Neo4j 2026 changelog: https://github.com/neo4j/neo4j/wiki/Neo4j-2026-changelog
- neo4j-graphrag knowledge graph builder: https://neo4j.com/docs/neo4j-graphrag-python/current/user_guide_kg_builder.html
- Microsoft GraphRAG indexing methods: https://microsoft.github.io/graphrag/index/methods/
- GraphRAG-Bench: https://arxiv.org/abs/2506.05690
- Production-proofing the Cypher MCP server: https://neo4j.com/blog/developer/production-proofing-cypher-mcp-server/
- Neo4j memory configuration: https://neo4j.com/docs/operations-manual/current/performance/memory-configuration/
- OWASP RAG security cheat sheet: https://cheatsheetseries.owasp.org/cheatsheets/RAG_Security_Cheat_Sheet.html
