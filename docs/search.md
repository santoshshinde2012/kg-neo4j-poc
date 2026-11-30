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
| `rerank` (default) | the fused list put in a better order by a re-rank step that rewards the question's words, the exact phrase and the document and section named in the where-am-I line |

`--as-of DATE` keeps only the document versions that were valid on that date, so a question asked about March sees version 1 of an agreement and a question about August sees version 2. Hidden content (comments, speaker notes, tracked changes) is never returned.

## Embeddings

`docs index` embeds every chunk that may be searched, stores the vector, and saves the name of the embedding model on the chunk (`embedding_model`). The default embedder is a deterministic hashing embedder (256 dimensions): it needs no network and it matches shared words, not meaning. Set `KG_EMBED_MODEL` to use an Ollama embedding model instead; the vector size is learned from the model, and if it differs from the index the index is dropped and rebuilt with the new size. Changing the model means running `docs index` again, and the model name on each chunk shows which chunks were embedded with what.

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

- The re-rank step is rule based. A cross-encoder model would plug in through the same interface; none is included.
- Full-text search in Neo4j has no filter inside the index, so a large top-k is filtered afterwards; the vector search filters inside.
- Vectors live in Neo4j. Keeping them in an outside store linked by chunk id means writing another implementation of the same small interface.
