# Infrastructure, scaling, cost and the questions that come up

What a real deployment needs around this code, what the proof of concept uses in its place, and short answers to the questions readers ask most. Nothing on this page was measured on production data. Prices change, so none are quoted.

## One Neo4j for graph, vectors and keywords

The knowledge base and the graph live in one Neo4j database: the graph (nodes and relationships), a full-text index for keywords (`chunk_text`) and a vector index for embeddings (`chunk_vec`). One store means one backup, one deployment and one query language, and a retrieval step can start from a keyword hit and walk the graph in the same database.

| Part | What the proof of concept proves on Neo4j Community | What an Enterprise or Aura deployment adds |
|---|---|---|
| Graph, full-text and vector indexes in one database | Yes: `./run.sh verify` builds and queries all three | Nothing for this part |
| Read-only database user for answering | No: Community has one administrator, so read-only is enforced per query by a guard (`Neo4jReadOnlyRunner`) | A real read-only role |
| Clustering, online backup, rolling upgrades | No: backup is a stop-copy-start of one volume (`./run.sh backup`) | Yes |
| Per-database or per-label access rules | Not used: the code enforces the stored document access rules on every question (`src/kg_poc/docint/access.py`) | Yes |
| Graph Data Science (Leiden) | Yes: the Community edition of GDS is bundled in the image and enabled in `docker-compose.yml`; communities use `gds.leiden` (`src/kg_poc/adapters/neo4j_leiden.py`) | The Enterprise edition for more than four threads |

If the vector index must live elsewhere (plan B), `ChunkBackend` in `src/kg_poc/docint/search/ports.py` is the interface to implement, and the other stores stay.

## The pieces around it

| Piece a real system needs | Why | What the proof of concept uses instead |
|---|---|---|
| Versioned source file store | Keep every version and hash of every file; prove what was read | A folder; the front door records the SHA-256 and the manifest records version and dates |
| Job queue and workers | Ingest is bulk and slow; it must retry and resume | A single process; `./run.sh docs reingest` reads again only what changed |
| Run records database | Who ran what, with which settings, and the result | `.state/ops` files: the audit trail and the gap log (JSON lines) |
| Model gateway | One place for keys, rate limits, logging and the choice of model | Direct calls to a local Ollama server, off by default |
| Workflow tool that can retry and resume | Long jobs survive a crash | The extraction cache keyed by chunk text, extractor and prompt version means a rebuild after a crash makes no new model calls |
| Secret manager, TLS, alerting | Basic production hygiene | `.env` and plain Bolt on loopback; see the [production table](reference.md#production-readiness) |

## Scaling

- Ingest is bulk work: add workers that each take a share of the files. The pipeline is a function from entries to a build (`DocIntPipeline.build`), so a queue can hand it batches.
- Answering is small work: one question reads a few chunks. Add replicas of the answering process; they share the database and keep no state.
- Write in batches with `MERGE` so a retry does not duplicate nodes. The Neo4j adapters already write per document and per build with `MERGE`.
- Rebuild communities on a schedule (nightly is a good start), not on every document. `./run.sh docs graph communities --refresh` does it.
- Watch the numbers that show the first bottleneck: p95 answer time, files in review, and duplicate-looking entities (`./run.sh docs metrics`).

## Where the money goes

| Cost | Driver | Ways to cut it |
|---|---|---|
| Reading files | CPU for parsing, OCR for scans, a vision model for charts | Rules first, models only for the pages that need them; skip unchanged files (`docs reingest`) |
| Extraction | Model calls per chunk | Cheap model first, bigger model for the uncertain ones; cache by chunk text plus prompt version |
| Embeddings | One vector per chunk, again after a model change | Embed only new or changed chunks; the model name is stored per chunk so a change is visible |
| Storage | Text, vectors, page images | Keep images in the file store, not in the graph |
| Answering | A few chunks and one short model call per question | Route simple questions to search only; the router does this |
| People | Weekly review of the merge queue and the gap log | Fix the causes the gap log shows most |

`./run.sh docs metrics` prints cost per 1,000 pages and per question. The rate behind it (`COST_PER_CPU_HOUR`) is an assumption, so the figure compares runs on one machine and is not a price. No vendor price list was available to the authors, so any budget needs the vendors' current prices.

`KG_SPEND_CAP` turns that figure into a limit. Before `docs ingest` or `docs reingest` reads anything, the pages it is about to read (`FilePageCounter`: PDF pages, slides, and one page for any other file) are multiplied by the cost per 1,000 pages that earlier ingests measured. When the result is over the cap, the run stops with exit status 3 and a message that gives the pages, the estimate, the rate and the cap, and nothing is read or written. With no earlier ingest there is nothing to estimate from, so the first run goes ahead.

## Short answers

**Do long-context models make retrieval unnecessary?** No. A model that reads a whole folder still cannot show which page proves a claim, cannot tell which version was valid on a date, and costs more per question than reading three chunks. Retrieval gives a citation, a date filter and a small bill; a long context helps with the last step, reading the retrieved pages. The proof of concept keeps retrieval and checks every claim against the cited text.

**Does it work for other languages?** Not in version 1. Chunking, the extraction rules, the personal-data patterns and the hashing embedder assume English. A multilingual embedding model and per-language rules are the first things to add. It is decision 9 in the register.

**Do the lighter graph methods replace this?** They are different trade-offs. The table says which behavior of this proof of concept each one resembles, and which would need a pilot to compare.

| Method | Idea | What this POC has | Needs a pilot to compare |
|---|---|---|---|
| LazyGraphRAG | Build little up front, summarize at question time | Community reports are built ahead (`docs graph communities`); questions about the whole collection read them | Whether building at question time is cheaper for your corpus |
| LightRAG | Keep entities and relations with dual-level retrieval | Entities and relations plus chunk retrieval, fused by rank | Whether its retrieval beats rank fusion on your questions |
| HippoRAG | Spread relevance over the graph from the question's entities | A bounded graph walk for linked questions (`src/kg_poc/docint/qa/handlers.py`) | Whether spreading relevance finds more than a bounded walk |
| Self-RAG | The model judges its own draft | A rule check removes any claim the cited text does not support (`ClaimChecker`) | A model judge on top of the rule check |
| CRAG | Judge retrieval quality, retry when poor | One rewrite and retry when search finds nothing (`RuleRewriter`); the ladder declines when the fit is thin | A learned retrieval grader |
| Lost in the Middle | Models miss facts in the middle of long prompts | Few chunks per answer, best first, each cited | Measuring it with your model |

## Things that could not be confirmed

- Benchmark results for any of the methods above on this kind of corpus.
- Vendor price lists and the access-control options of each Neo4j edition.
- Quality of the optional Ollama paths (vision, extractor, embedder, writer): they are tested with a fake server only.
- OCR quality on real scans and handwriting: Tesseract and Apple Vision were exercised on one rendered page and the sample scan only, not on a set of real scans.
- ClamAV with the official signature database (the test uses a one-line database; run `freshclam` to load the real one) and equations in PDF files.
