# Finding chunks: vector, keyword, fusion, re-rank

Search works on the stored chunks. Every chunk is indexed together with its where-am-I line ("Globex Services Contract for Project Orion > 2. Notice period"), so a chunk that only says "either party may end this contract with 45 days written notice" can still be found by a question about the Globex contract.

```bash
./run.sh docs ingest
./run.sh docs index
./run.sh docs search "Globex notice days" --mode hybrid
./run.sh docs search "approval limit" --as-of 2026-02-01
./run.sh docs search-eval
```

## The four modes

| Mode | What it does |
|---|---|
| `keyword` | full-text search on `chunk_text` with the Cypher 25 SEARCH clause |
| `vector` | cosine search on the vector index `chunk_vec`, again with SEARCH, filtered inside the index by document |
| `hybrid` | both lists merged by reciprocal rank fusion: each list gives a chunk 1 / (60 + rank) and the sums decide. Raw scores (cosine and full-text) are never added |
| `rerank` (default) | the fused list put in a better order by a re-rank step. With the local models it is a cross-encoder that reads the question and each chunk together; without them it is a word-overlap step that rewards the question's words, the exact phrase and the document and section named in the where-am-I line |

`--as-of DATE` keeps only the document versions that were valid on that date, so a question asked about March sees version 1 of an agreement and a question about August sees version 2. Hidden content (comments, speaker notes, tracked changes) is never returned.

## Embeddings

`docs index` embeds every chunk that may be searched, stores the vector, and saves the name of the embedding model on the chunk (`embedding_model`). Which embedder, re-ranker and name detector run is chosen by `KG_MODELS`:

| | Local models (`./run.sh models`) | Offline fallbacks |
|---|---|---|
| Embeddings | `sentence-transformers/all-MiniLM-L6-v2`, 384 dimensions, pinned to one commit | A deterministic hashing embedder (256 dimensions). It needs nothing installed and matches shared words, not meaning |
| Re-ranking | `cross-encoder/ms-marco-MiniLM-L6-v2`, pinned to one commit | The word-overlap re-ranker (`OverlapReranker`) |
| Names in personal-data masking | spaCy `en_core_web_sm` (see [protection](protection.md#personal-data-is-masked-before-the-indexes)) | Patterns only, no names |

`auto` (the default) uses the local models when they are installed and downloaded and otherwise the fallbacks with one warning; `local` insists and stops with the command to run; `offline` never loads them. `KG_EMBED_MODEL` still selects an Ollama embedding model, and wins for embeddings. The models load on first use, so commands that never embed or re-rank start as fast as before, and nothing is ever downloaded except by `./run.sh models`.

The vector size is learned from the model. If it differs from the index, `docs index` drops the index and builds it again with the new size. Questions are embedded with the model named on the indexed chunks: when the index was built offline (`hashing-256`) and the local models are installed since, questions use the offline embedder, with one warning, until `docs index` runs again. Only when no available embedder matches the index is a question refused with a message that says to run `docs index` (HTTP 503 from the API), instead of searching vectors of another size. A reader who may see no document never reaches the index at all. Changing the model therefore means running `docs index` again; the model name on each chunk shows which chunks were embedded with what. `docs index` writes the vectors 1,000 per transaction (`STORE_BATCH`), so one write never holds the whole corpus; a failed run is repaired by running it again, because every chunk is written again.

`./run.sh models test` runs the golden questions (41 of 43 pass without Neo4j, the same two counting questions need it) and the 86 red-team cases on the real models too. They pass with unchanged thresholds. They found one real problem on the way: the small name model takes product names such as "Omega Bolt" and defined terms such as "the Supplier" for people, which erased words a question needed. Names are therefore looked for in prose and in person columns only, and a name that follows an article, ends in a company word or is a part of a document (Annex B) is left alone.

The vector index is created with the server's defaults. On the Neo4j used here, that means binary quantization; the POC does not measure recall with and without it.

## Does the where-am-I line help

`docs search-eval` asks 14 questions (`data/docint/gold/search.json`) in every mode, once with the line indexed and once without, and prints the share of questions whose right chunk is in the top 3:

| Strategy | Without the line | With the line |
|---|---|---|
| keyword | 0.71 | 1.00 |
| vector | 0.64 | 1.00 |
| hybrid | 0.71 | 1.00 |
| rerank | 0.86 | 1.00 |

On this small corpus the line lifts every mode, and fusion with re-rank gives the best order of the right chunk (mean reciprocal rank 0.96). That shows the benefit of the context line on our own files; it is a sample of 14 questions with a hashing embedder, not a benchmark, so the size of the lift will differ with real documents and a real embedding model.

## Limits

- Without the local models the re-rank step is rule based (word overlap). The cross-encoder of `./run.sh models` runs behind the same interface, and the saved guides were captured with the fallback.
- Full-text search in Neo4j has no filter inside the index, so a large top-k is filtered afterwards; the vector search filters inside.
- Vectors live in Neo4j. Keeping them in an outside store linked by chunk id means writing another implementation of the same small interface.
