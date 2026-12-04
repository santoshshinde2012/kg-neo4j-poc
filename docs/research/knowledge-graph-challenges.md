# Neo4j knowledge graph: challenges and POC coverage

The current challenges and best practices for each part of a Neo4j knowledge graph, as of December 2026, with a source
for each. Every challenge is checked against this proof of concept: **covered**, **partial**, **gap**, or **out of
scope** (Enterprise or Aura only, or work for a production deployment rather than a local POC). A row marked
**covered (Community equivalent)** names what this POC does where Neo4j Community lacks the feature itself.

Contents: [result in brief](#result-in-brief) ·
[ingestion](#a-ingestion-and-parsing) · [chunking](#b-chunking-and-lexical-graph) ·
[extraction](#c-llm-extraction-and-schema-design) · [entity resolution](#d-entity-resolution) ·
[embeddings](#e-embeddings-and-vector-indexes) · [retrieval](#f-retrieval) ·
[grounding](#g-grounding-citations-and-hallucination-control) · [access control](#h-access-control) ·
[updates](#i-incremental-updates-deletes-versioning-and-freshness) · [evaluation](#j-evaluation) ·
[security](#k-security-prompt-injection-and-pii) · [performance](#l-performance-and-scale) ·
[operations](#m-operations-backup-upgrades-monitoring) · [observability](#n-observability-and-cost) ·
[what practitioners report](#what-practitioners-report-2025-2026) ·
[what is new](#whats-really-new-in-knowledge-graphs-2025-2026) · [remaining gaps](#remaining-gaps) ·
[key sources](#key-sources)

## Result in brief

Every row is now covered or has a stated reason. The gaps a local POC can close were closed in small changes (see the
CHANGELOG): batched vector writes, server-side transaction limits, request ids with an access log, a dependency audit,
vector quantization with a recall check, judged faithfulness (lexical, HHEM-2.1-Open or a local model) with citation
precision, a graph-off answer baseline, OpenTelemetry to the console or an OTLP collector, model-written chunk context,
OCR quality per page, an optional vision-language page reader, a plan regression test, a Prometheus-format metrics
endpoint and an optional TLS profile. Where Neo4j Community cannot do something (roles, clustering, online backup, its
own metrics endpoint, the native `VECTOR` type, sharding), the row names the Community equivalent used instead. The
section [what practitioners report](#what-practitioners-report-2025-2026) lists the problems people actually hit in
issues and forums, and where this POC stands on each.

## (a) Ingestion and parsing

| Challenge | Best practice (2025-2026) | Source | POC status | Evidence |
|---|---|---|---|---|
| Layout, tables and reading order are lost in plain text extraction | Use a layout-aware parser such as Docling, keep tables and sections as structure, and benchmark on your own documents | https://arxiv.org/abs/2501.17887 | covered | Readers keep sections, tables, lists, footnotes, equations and captions (`examples/one-pdf/queries/trace-*.cypher`). Hard scanned pages can go through a local vision-language model (`KG_PAGE_VLM`, checked line by line against OCR); on the two-column sample page it kept column order where OCR broke the lines |
| OCR errors flow into retrieval and answers | Measure OCR quality. Vision-language parsers (PaddleOCR-VL, the OmniDocBench leaders) beat classic OCR on hard pages | https://arxiv.org/abs/2412.02592 | covered | Every OCR line has a confidence; chunks keep it (weighted by words) and answers citing a weak page warn. `docs ocr-quality` scores each page and marks pages below 0.6 for review. A vision-language model is optional (`KG_PAGE_VLM`, off by default) and every line it reads is checked against OCR |
| Visually rich documents (charts, scans) | Retrieve from page images as well as text (VDocRAG) | https://openaccess.thecvf.com/content/CVPR2025/papers/Tanaka_VDocRAG_Retrieval-Augmented_Generation_over_Visually-Rich_Documents_CVPR_2025_paper.pdf | covered (text route) | `KG_PAGE_VLM` turns page images into OCR-checked text, and charts are read by `KG_VISION_MODEL` with their numbers checked. Retrieval over page images themselves (VDocRAG) needs a multimodal embedding index; the text route keeps every answer citable to a passage, so it stays the choice here |
| Damaged or hostile files | Scan files on intake, hold what fails, keep a review queue | https://cheatsheetseries.owasp.org/cheatsheets/RAG_Security_Cheat_Sheet.html | covered | Malware check (`KG_MALWARE_SCANNER`), a review queue for damaged files, `docs ingest-report` |

## (b) Chunking and lexical graph

| Challenge | Best practice (2025-2026) | Source | POC status | Evidence |
|---|---|---|---|---|
| A chunk loses the context it came from | Contextual retrieval: add a short context to each chunk before embedding it (35% fewer failed retrievals, 49% with BM25) | https://www.anthropic.com/research/contextual-retrieval | covered | A rule-written "where am I" line on every chunk, plus an optional model-written note (`KG_CONTEXT_MODEL`, cached), measured with `docs search-eval` ([search.md](../search.md#model-written-chunk-context-optional)) |
| Fixed-size chunks split meaning | Chunk by structure. Late chunking embeds the whole document first | https://arxiv.org/abs/2409.04701 | covered | Chunks follow sections and blocks; tables and lists are never cut |
| Answers cannot be traced back to the page | Keep Document, Section and Chunk nodes with positions (the lexical graph pattern) | https://neo4j.com/docs/neo4j-graphrag-python/current/user_guide_kg_builder.html | covered | Lexical graph with provenance (`view-citation-path.cypher`) |

## (c) LLM extraction and schema design

| Challenge | Best practice (2025-2026) | Source | POC status | Evidence |
|---|---|---|---|---|
| Schema-free extraction makes noisy, inconsistent graphs | Give the extractor a schema (node and relation types, allowed patterns) and validate its output | https://neo4j.com/blog/developer/unstructured-text-to-knowledge-graph/ | covered | A fixed ontology with validation rules (`schema-*.cypher`) |
| Extraction hallucinates or leaves facts out | Measure both, and keep a pointer from every fact to its source chunk | https://arxiv.org/abs/2502.05239 | covered | Entities link to the chunks they came from (`view-entities-in-chunks.cypher`); `docs graph eval` has a minimum score |
| Extraction is the main indexing cost | Graph extraction is about 75% of GraphRAG indexing cost. Use a small model first, cache, or build lazily | https://microsoft.github.io/graphrag/index/methods/ | covered | Local models or offline rules (`KG_MODELS`), no paid model by default, and a spend cap (`KG_SPEND_CAP`) |
| The KG builder in neo4j-graphrag is still experimental | Pin the version and keep it behind your own interface | https://pypi.org/project/neo4j-graphrag/ | out of scope (by design) | The POC has its own pipeline behind ports, so an experimental builder is not a dependency |

## (d) Entity resolution

| Challenge | Best practice (2025-2026) | Source | POC status | Evidence |
|---|---|---|---|---|
| The same thing appears under many names | Normalize names, then match by fuzzy or embedding similarity per label, and keep merges reversible | https://neo4j.com/labs/agent-memory/explanation/resolution-deduplication/ | covered | A resolver plus `SAME_AS` links (`same-as.cypher`), so the source nodes are kept |
| Default resolvers merge only an exact label and name | Add fuzzy or model-based resolvers on purpose | https://neo4j.com/docs/neo4j-graphrag-python/current/user_guide_kg_builder.html | covered | Rules that tell close product codes apart |
| A wrong merge spreads | Keep a review step and an evaluation set for merges | https://arxiv.org/abs/2510.20345 | covered | Golden graph tests, plus a human review queue: `docs graph review` lists pairs the judge could not decide, `docs graph decide` records a verdict kept across rebuilds, and `docs graph undo` takes back any merge (no entity is ever deleted) |

## (e) Embeddings and vector indexes

| Challenge | Best practice (2025-2026) | Source | POC status | Evidence |
|---|---|---|---|---|
| Changing the model changes the dimensions | Neo4j has no ALTER for a vector index: drop it, create it again and re-embed. Store the model name with each vector | https://neo4j.com/labs/agent-memory/how-to/migrate-embedding-model/ | covered | `ensure_index` drops and recreates; the query embedding uses the model of the index |
| Filtering after a vector search loses results | Cypher 25 `SEARCH` with `WHERE` filters inside the index (2026.01 and later) | https://neo4j.com/blog/developer/vector-search-with-filters-in-neo4j-v2026-01-preview/ | covered | `chunk_vec` is created `WITH [c.doc_id]` and the query filters on `doc_id IN` |
| Vector search alone misses exact terms | Hybrid: full-text plus vector, fused (RRF or linear), then reranked | https://neo4j.com/blog/developer/hybrid-retrieval-graphrag-python-package/ | covered | Keyword, vector, hybrid and rerank modes; `docs search-eval` |
| Quantization trades recall for memory | `vector.quantization.type` (none, scalar or binary) since 2026.06. Measure recall before and after | https://neo4j.com/docs/cypher-manual/25/indexes/semantic-indexes/vector-indexes/ | covered | `KG_VECTOR_QUANTIZATION` sets it explicitly and `docs vector-recall` measures recall at k against an exact search. On a 600-chunk test: none 1.000, scalar 0.983, binary 1.000 |
| Native `VECTOR` type | Needs block format (Enterprise or Aura); Community indexes `LIST` properties | https://neo4j.com/docs/cypher-manual/25/indexes/semantic-indexes/vector-indexes/ | out of scope (Enterprise) | Needs the block store format, which Community does not have. Community indexes `LIST<FLOAT>` embeddings with the same vector index, quantization and `SEARCH` clause, so nothing in retrieval changes |
| One large write transaction for every embedding | Write in batches of about 1,000 to 10,000 rows per transaction | https://neo4j.com/docs/data-ingestion-guide/best-practices/transactional-and-concurrent-cypher-ingestion/ | covered | `STORE_BATCH` is 1,000 in `src/kg_poc/adapters/neo4j_search.py` |

## (f) Retrieval

| Challenge | Best practice (2025-2026) | Source | POC status | Evidence |
|---|---|---|---|---|
| Whole-collection questions | Community summaries (Leiden). Dynamic community selection uses 77% fewer tokens; LazyGraphRAG summarizes at question time | https://www.microsoft.com/en-us/research/blog/graphrag-improving-global-search-via-dynamic-community-selection/ | covered | GDS Leiden communities and reports (`docs graph communities`) |
| Mixing local and global search | DRIFT search starts global and drills into local | https://www.microsoft.com/en-us/research/blog/introducing-drift-search-combining-global-and-local-search-methods-to-improve-quality-and-efficiency/ | out of scope (reason) | DRIFT needs several large-model calls per question (a global primer, follow-up questions, local searches). The router covers the same need without a model: big-picture questions read community reports, linked questions walk the graph, and `docs answer-baseline` shows when the graph helps |
| Text-to-Cypher can write or run away | Read-only connection, timeout, row limit, allow-list or templates | https://neo4j.com/blog/developer/production-proofing-cypher-mcp-server/ | covered | Template planner only: read routing, a 5 s timeout and 100 rows (`src/kg_poc/docint/qa/cypher.py`) |
| Multi-hop questions | Expand from seed chunks through entities (graph expansion, personalized PageRank as in HippoRAG 2) | https://arxiv.org/html/2502.14802 | covered | Retrieval expansion (`retrieval-expansion.cypher`); a router picks graph, table or text |
| Graph retrieval is not always better | GraphRAG-Bench (ICLR 2026): graphs help reasoning and summaries, plain RAG ties or wins on simple facts. Route by question type | https://arxiv.org/abs/2506.05690 | covered | A question router and `docs ask-eval` per question type |

## (g) Grounding, citations and hallucination control

| Challenge | Best practice (2025-2026) | Source | POC status | Evidence |
|---|---|---|---|---|
| A correct answer may not be supported by its source | Check faithfulness apart from correctness, and check each citation | https://dl.acm.org/doi/10.1145/3731120.3744592 | covered | A support check: each claim quotes its evidence, otherwise the answer is "could not find" (`src/kg_poc/answering/support.py`) |
| Citations point to the wrong passage | Score citations (CiteEval, CiteCheck) | https://arxiv.org/abs/2506.01829 | covered | Quoted evidence is checked against the chunk, every claim is judged against what it cites, and `docs ask-eval` reports ALCE citation precision (0.667 on the one-PDF set: the counting answer also cites each counted name, which is not needed) |
| Refusing beats guessing | Return "not found" with what was searched | https://arxiv.org/html/2504.14891 | covered | A user without rights gets "could not find" and the searched sources |

## (h) Access control

| Challenge | Best practice (2025-2026) | Source | POC status | Evidence |
|---|---|---|---|---|
| Retrieval must respect document rights | Filter by permission before the model sees the text, deny by default | https://aws.amazon.com/blogs/security/authorizing-access-to-data-with-rag-implementations/ | covered | Deny-by-default access list per document, groups from a Keycloak sign-in, filtered inside the vector index |
| Database-level enforcement | Property-based access control and roles are Enterprise; Community has one administrator | https://neo4j.com/docs/operations-manual/current/authentication-authorization/property-based-access-control/ | covered (Community equivalent) | Community has no roles or property-based access, so the rules are enforced in the application: deny by default, every query scoped to the requester's documents, read access mode for answers, and a leakage test with four users. Direct Bolt or Browser access bypasses it, so Bolt binds to 127.0.0.1 and can require TLS (documented in [Sign-in](../sign-in.md)) |
| Rights change after indexing | Read membership live or with a short TTL, and refresh access lists from the source | https://docs.fga.dev/modeling/agents/rag-authorization | covered | `KG_MEMBERSHIP=live`, `docs acl-refresh --check` |
| Read-only role for the answering path | Separate reader and publisher roles | https://neo4j.com/docs/operations-manual/current/authentication-authorization/built-in-roles/ | covered (Community equivalent) | A second database user would still be an administrator on Community, so it adds nothing. The equivalent: answers run in read access mode through `Neo4jReadOnlyRunner` with templates, a time and row limit and only `gds.*` procedures, and an integration test proves writes in a subquery or a write procedure are refused |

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
| Faithfulness and context metrics | RAGAS-style judge scores (faithfulness, context precision and recall) | https://docs.databricks.com/aws/en/mlflow3/genai/eval-monitor/third-party-scorers/ragas.md | covered | `docs quality` and `docs ask-eval` judge every claim against its cited evidence: a deterministic lexical judge by default, HHEM-2.1-Open (`KG_JUDGE_MODEL=hhem`) or a local model at temperature 0, and `--min-faithfulness` as a gate |
| Is the graph worth it | Compare against plain RAG on the same questions | https://dl.acm.org/doi/pdf/10.1145/3770855.3817575 | covered | `docs answer-baseline` asks the golden questions with the graph off (vector only, hybrid) and on: 31 of 43 against 43 of 43 on the sample corpus, 4 of 6 against 6 of 6 on the one-PDF corpus, faithfulness 1.00 in all (saved in `results/eval/`). The graph and router win only on counting, overview, linked and table-cell questions; simple facts tie |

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
| Plans regress | Check `PROFILE` and `EXPLAIN` for the hot queries | https://neo4j.com/docs/cypher-manual/current/planning-and-tuning/execution-plans/ | covered | `tests/integration/test_query_plans.py` plans every answer-path query with `EXPLAIN`; its first run found two counting queries scanning every mention, fixed with the `mention_entity` index |
| GDS Community limits | Community GDS uses at most 4 cores | https://neo4j.com/docs/graph-data-science/current/installation/System-requirements/ | out of scope (reason) | Community GDS uses at most 4 cores; Leiden on the POC graph takes well under a second, so the limit does not bite |
| Scale out | Infinigraph sharding (Enterprise, September 2025) | https://neo4j.com/press-releases/neo4j-launches-infinigraph/ | out of scope (Enterprise) | Infinigraph sharding is Enterprise; one local instance holds the POC easily |

## (m) Operations: backup, upgrades, monitoring

| Challenge | Best practice (2025-2026) | Source | POC status | Evidence |
|---|---|---|---|---|
| Backup on Community | Online backup is Enterprise; Community uses an offline dump | https://neo4j.com/docs/operations-manual/current/backup-restore/offline-backup/ | covered | `./run.sh backup` and `./run.sh restore`, with a drill |
| Calendar versions (2025.x, 2026.x) move fast | Pin the digest, read the changelog, upgrade with a backup. 5.26 LTS is supported to June 2028 | https://neo4j.com/docs/upgrade-migration-guide/current/version-2025-2026/ | covered | Digest-pinned 2026.10.2 and Cypher 25; upgrade path in [Operations](../operations.md) |
| Metrics endpoint | The Prometheus endpoint is Enterprise only | https://github.com/neo4j/neo4j/issues/13635 | covered (Community equivalent) | Neo4j's own Prometheus endpoint is Enterprise, so the API serves `GET /metrics` (requests, durations, answers per rung), with `./run.sh health --json` for the database |
| Vulnerable dependencies | Scan the lock file on every change | https://pypi.org/project/pip-audit/ | covered | `./run.sh deps-audit` (pinned pip-audit); the images are not scanned |
| High availability and TLS | Clusters and `neo4j+s://` | https://neo4j.com/docs/operations-manual/current/backup-restore/planning/ | partial (TLS done, HA impossible on Community) | Optional TLS profile: Bolt with TLS required and the API over HTTPS, both checked against a local CA (`./run.sh tls-certs`). Clustering is Enterprise; the Community equivalent is restart policies, health checks on every container, and a tested offline backup and restore |

## (n) Observability and cost

| Challenge | Best practice (2025-2026) | Source | POC status | Evidence |
|---|---|---|---|---|
| No link between a user report and the logs | A request id on every response and every log line | https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/retrieval.md | covered | `X-Request-ID` header, `request_id` in JSON logs, one access line per request |
| Standard traces for retrieval and model calls | OpenTelemetry GenAI spans and token metrics | https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/gen-ai-token-metrics.md | covered | `KG_OTEL=console` or `otlp` (to the Jaeger profile, checked live): a `retrieval` span per search and a client span per Ollama call with token counts; no question text recorded |
| Model cost runs away | A budget cap and spend per stage | https://www.microsoft.com/en-us/research/blog/lazygraphrag-setting-a-new-standard-for-quality-and-cost/ | covered | `KG_SPEND_CAP`, `docs metrics`, the audit trail |

## What practitioners report (2025-2026)

Best-practice pages say what should work. Issue trackers, forums and threads show what breaks. These are the problems
that come up again and again in 2025-2026 in the projects people use to build graphs on Neo4j, with the latest fix or
option and where this POC stands. "Discussed" is a rough sense of how often the problem appears across the sources.

| Problem | What breaks | Discussed | Latest options | Trade-off | This POC |
|---|---|---|---|---|---|
| Model rate limits during graph building | Large ingests fail or crawl: neo4j-graphrag-python had no rate limiting in `SimpleKGPipeline` ([#295](https://github.com/neo4j/neo4j-graphrag-python/issues/295), March 2025); Microsoft GraphRAG 2.x indexed far slower because `requests_per_minute: auto` meant one request a minute ([discussion #1971](https://github.com/microsoft/graphrag/discussions/1971)), and the community-summary limiter was hard-coded until [PR #2056](https://github.com/microsoft/graphrag/pull/2056) (September 2025) | very often | Rate limiting on every LLM interface in neo4j-graphrag-python (late 2025); explicit limits in GraphRAG settings | Slower runs that finish beat fast runs that fail | Rule extraction by default; the Ollama extractor has a time limit, retries with backoff and an on-disk cache |
| Malformed model output | Bad JSON leaves only Chunk nodes ([neo4j-graphrag-python #241](https://github.com/neo4j/neo4j-graphrag-python/issues/241)); Graphiti depends on structured output and small local models fail ([Graphiti README](https://github.com/getzep/Graphiti)) | often | `enforce_schema` in neo4j-graphrag-python ([PR #315](https://github.com/neo4j/neo4j-graphrag-python/pull/315)); JSON-object mode in Graphiti | Strict schemas drop facts the schema did not expect | The ontology checker rejects unknown labels and low-confidence facts; the judge falls back to the lexical judge on an unreadable reply |
| Model-written labels break Cypher | LightRAG wrote the reserved label `attribute` and hit a Cypher syntax error, and a delete left chunks and cache behind ([#2442](https://github.com/HKUDS/LightRAG/issues/2442), December 2025); Graphiti hit a Cypher type error on nested maps ([#418](https://github.com/getzep/graphiti/issues/418)) | sometimes | Fixed delete in LightRAG 1.4.9.9; flatten properties before writing | Labels from a fixed ontology are less flexible | Labels come only from the ontology and every write is parameterized; `docs delete` removes a document through one tested service |
| Duplicate entities and edges | LightRAG made duplicate Neo4j nodes until it keyed on `entity_id` ([PR #1036](https://github.com/HKUDS/LightRAG/pull/1036), March 2025) and fuzzy merging of name variants is still a request ([#1323](https://github.com/hkuds/lightrag/issues/1323)); Cognee duplicated edges on re-run ([#2557](https://github.com/topoteretes/cognee/issues/2557), Neo4j fix in [PR #4188](https://github.com/topoteretes/cognee/pull/4188)); the LlamaIndex property graph index has no semantic dedupe ([discussion #22618](https://github.com/run-llama/llama_index/discussions/22618)) | very often | Stable ids plus `MERGE`; layered entity resolution | Aggressive merging spreads a wrong merge | Five resolution layers with a human decision layer and `SAME_AS` evidence; rebuilds are idempotent (tested) |
| Graph RAG is not better than vector search | Users report Neo4j's LLM Graph Builder no better than plain vector search, and that dedupe and Leiden settings matter ([r/Rag](https://www.reddit.com/r/Rag/comments/1i1980p/neo4js_llm_graph_builder_seems_useless/)); precomputed GraphRAG summaries are costly and do not scale linearly ([Hacker News](https://news.ycombinator.com/item?id=45036944)) | very often | Route by question type; measure against a plain baseline (GraphRAG-Bench) | Routing rules need maintenance | Measured: `docs answer-baseline` shows plain search ties on simple facts and the graph wins only on counting, overview and linked questions, so the router sends only those to the graph |
| Slow ingest and toy limits | About 20 seconds per chunk with Graphiti and doubts about production maturity ([r/Rag](https://www.reddit.com/r/Rag/comments/1mkqjjq/my_experience_with_graphrag/)); the public LLM Graph Builder processes only the first 50 chunks ([#1231](https://github.com/neo4j-labs/llm-graph-builder/issues/1231)) | often | Cache extraction by content hash; batch writes | Caches need invalidation by prompt version | Extraction cache keyed by extractor, prompt version and text; batched vector writes; re-ingest skips unchanged files by hash |
| Vector search memory and speed on Neo4j | A Hacker News thread called Neo4j slow and memory-hungry for vectors, with a Neo4j product manager replying ([May 2025](https://news.ycombinator.com/item?id=43980477)); the vector index lives in the OS file cache, not the heap or page cache ([docs](https://neo4j.com/docs/operations-manual/current/performance/vector-index-memory-configuration/)) | often | Rescored binary quantization, the default for new indexes in 2026.09 on Aura, Enterprise and Community, about 5x the throughput of 2026.08, 224 MB instead of 896 MB for one million 768-dimension vectors; rebuild indexes after upgrading ([Neo4j blog, September 2026](https://neo4j.com/blog/genai/rescored-binary-vector-search-in-neo4j-search-more-with-less-memory/)) | Some recall loss, which has to be measured | Quantization is set explicitly (so an upgrade cannot change it) and `docs vector-recall` measures the loss |
| A read-only agent tool that can write | `mcp-neo4j-cypher` checked queries by keyword; `CALL` and APOC procedures got around its read-only mode (CVE-2026-35402, [GHSA-x3cv-r3g3-fpg9](https://github.com/neo4j-contrib/mcp-neo4j/security/advisories/GHSA-x3cv-r3g3-fpg9), April 17, 2026, fixed in 0.6.0 with an `EXPLAIN` check). The advisory says only database permissions guarantee safety | sometimes, high impact | Read access mode on the server, a procedure allowlist, a read-only database user (Enterprise roles) | Community has no per-user roles | Template-only Cypher in read access mode with a time and row limit; only `gds.*` procedures are allowed; an integration test proves a write in a subquery or a write procedure is refused |
| Text-to-Cypher writes wrong queries | Generated Cypher uses the wrong schema or direction | often | Schema pruning plus `validate_cypher` ([LangChain](https://docs.langchain.com/oss/python/integrations/graphs/neo4j_cypher)); the neo4j/text2cypher-2025v1 dataset (40.4k rows) and a fine-tuned Gemma 3 ([Neo4j blog](https://neo4j.com/blog/news/text2cypher-vertex-ai/)) | Free-form Cypher covers more questions | Templates only, by design; a question outside them is not counted by query |
| Model judges are noisy | RAGAS faithfulness varies from run to run (standard deviation 0.06, ICC 0.91, [KTH thesis](https://kth.diva-portal.org/smash/get/diva2:2011726/FULLTEXT02.pdf)); judges disagree with people and with each other ([arXiv 2412.12509](https://arxiv.org/html/2412.12509v2), [ACL Findings 2025](https://doi.org/10.18653/v1/2025.findings-acl.1175)) | often | Temperature 0, structured verdicts, repeated runs; a trained local scorer such as [Vectara HHEM-2.1-Open](https://huggingface.co/vectara/hallucination_evaluation_model) | Deterministic checks miss paraphrases | A deterministic lexical judge by default, HHEM-2.1-Open as a fixed local scorer, a model judge as an option, all reported with the judge's name |
| No standard telemetry | Every framework logs tokens and latency its own way | growing | OpenTelemetry GenAI semantic conventions v0.1.0 (November 21, 2026, first standalone release, still Development): `gen_ai.retrieval` spans, `gen_ai.client.inference.operation.*_tokens` histograms replacing `gen_ai.client.token.usage` ([release](https://github.com/open-telemetry/semantic-conventions-genai/releases/tag/v0.1.0)) | Names may still change | Spans and metrics use these names; console or OTLP export, checked live against Jaeger |
| OCR text of unknown quality | Scanned text flows into answers with no sign that it was guessed | often | Aggregate line confidence per page and send low pages to review (AWS suggests below 70%, [AWS blog](https://aws.amazon.com/blogs/machine-learning/process-multi-page-documents-with-human-review-using-amazon-bedrock-data-automation-and-amazon-sagemaker-ai/)) | Thresholds depend on the engine | Page scores with `docs ocr-quality`, review below 0.6, answer warnings below 0.8 |

## What's really new in knowledge graphs (2025-2026)

| Idea | What it is | Adopted or hype | Source | Fit for this POC |
|---|---|---|---|---|
| Cypher 25 and the `SEARCH` clause | The default Cypher since 2026.02; `SEARCH` puts filtered vector search inside `MATCH` | adopted | https://neo4j.com/docs/cypher-manual/25/clauses/search/ | in use |
| Vector quantization | Scalar or binary quantization since 2026.06, binary out of preview in 2026.07 | adopted | https://github.com/neo4j/neo4j/wiki/Neo4j-2026-changelog | set explicitly, recall measured |
| Rescored binary vector search | The default for new vector indexes from 2026.09 in every edition, about 5x the 2026.08 throughput at a quarter of the memory | adopted, vendor-reported | https://neo4j.com/blog/genai/rescored-binary-vector-search-in-neo4j-search-more-with-less-memory/ | in use, measured with `docs vector-recall` |
| OpenTelemetry GenAI conventions v0.1.0 | The first standalone release (November 2026) of span and metric names for retrieval, inference and embeddings | adopted, still Development | https://github.com/open-telemetry/semantic-conventions-genai/releases/tag/v0.1.0 | in use (`KG_OTEL`) |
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

Nothing a local POC can build is left open. What stays out is out for a reason:

| Item | Why | Community equivalent here |
|---|---|---|
| Database roles, a read-only user, property-based access | Enterprise only; every Community user is an administrator | Application-level access rules, read access mode, template Cypher, a leakage test |
| Clustering and high availability | Enterprise only | Restart policies, health checks, a tested offline backup and restore |
| Online backup | Enterprise only | `./run.sh backup` and `restore` with a restore drill |
| Neo4j's Prometheus endpoint | Enterprise only | `GET /metrics` on the API and `./run.sh health --json` |
| Native `VECTOR` type, Infinigraph | Block format and sharding are Enterprise | `LIST<FLOAT>` embeddings with the same vector index; one instance |
| DRIFT search, retrieval over page images | Need a large model per question, or a multimodal index | The router with community reports; OCR-checked page text |
| Image scanning, a secret manager, real certificates | Deployment pipeline work | `deps-audit`, digest-pinned images, `.env` with mode 600, a local CA |

## Key sources

- Vector indexes (Cypher 25): https://neo4j.com/docs/cypher-manual/25/indexes/semantic-indexes/vector-indexes/
- Neo4j 2026 changelog: https://github.com/neo4j/neo4j/wiki/Neo4j-2026-changelog
- neo4j-graphrag knowledge graph builder: https://neo4j.com/docs/neo4j-graphrag-python/current/user_guide_kg_builder.html
- Microsoft GraphRAG indexing methods: https://microsoft.github.io/graphrag/index/methods/
- GraphRAG-Bench: https://arxiv.org/abs/2506.05690
- Production-proofing the Cypher MCP server: https://neo4j.com/blog/developer/production-proofing-cypher-mcp-server/
- Neo4j memory configuration: https://neo4j.com/docs/operations-manual/current/performance/memory-configuration/
- OWASP RAG security cheat sheet: https://cheatsheetseries.owasp.org/cheatsheets/RAG_Security_Cheat_Sheet.html
- Rescored binary vector search in Neo4j: https://neo4j.com/blog/genai/rescored-binary-vector-search-in-neo4j-search-more-with-less-memory/
- mcp-neo4j-cypher read-only bypass advisory: https://github.com/neo4j-contrib/mcp-neo4j/security/advisories/GHSA-x3cv-r3g3-fpg9
- OpenTelemetry GenAI semantic conventions v0.1.0: https://github.com/open-telemetry/semantic-conventions-genai/releases/tag/v0.1.0
- Contextual retrieval: https://www.anthropic.com/news/contextual-retrieval
