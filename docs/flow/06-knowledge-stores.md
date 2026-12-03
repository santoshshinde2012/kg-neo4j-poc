# Knowledge stores

Part 6 of 7 in the [document flow](README.md). Previous: [Graph building](05-graph-building.md). Next: [Use and operate](07-use-and-operate.md).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../images/flow-knowledge-stores-dark.svg">
    <img src="../images/flow-knowledge-stores-light.svg" alt="Stage diagram: chunks and the entity graph are kept in four stores inside one Neo4j database: the knowledge graph, the vector index, provenance and versions, and the keyword index." width="760">
  </picture>
</p>

Everything built so far lives in one Neo4j database, in four forms that answer different kinds of question: the
graph (how things connect), a vector index (what means something similar), provenance and versions (where it came from and
when it was valid) and a keyword index (the exact word). This guide queries each directly.

Every output below was captured from a real run on the sample (`scripts/capture_flow.sh`), and a test checks that this page still matches the saved files.

<!-- stage-facts:begin -->
- **In:** The chunks and the entity graph.
- **Out:** The stored graph, a vector index, a keyword index and the provenance of every chunk.
- **Command:** `./run.sh docs index`
<!-- stage-facts:end -->

## The step guides

<!-- steps:begin -->
Each box has its own guide, with a real input, the exact command, the real output and the proof:

| Step | Guide | What it shows |
|---|---|---|
| 1 | [Knowledge graph](06-knowledge-stores/01-knowledge-graph.md) | Documents, sections, chunks, mentions, entities, facts and communities are nodes and relationships in one graph, so a question can walk from an answer to its page. |
| 2 | [Vector index](06-knowledge-stores/02-vector-index.md) | Each chunk is turned into a vector and stored with the name of the model that made it, in a Neo4j vector index. |
| 3 | [Provenance and versions](06-knowledge-stores/03-provenance-and-versions.md) | Every document is a version with valid dates, and every chunk keeps its page, box and where-am-I line. |
| 4 | [Keyword index](06-knowledge-stores/04-keyword-index.md) | A full-text index finds the exact word, which is what a clause number or a product code needs and a vector search can miss. |
<!-- steps:end -->

## Step 1: Knowledge graph

Documents, sections, chunks, mentions, entities, facts and communities are nodes and relationships in one graph, so a question can walk from an answer to its page.

**Input**

The result of the graph build:

<!-- output: s5-build -->
```text
graph run graph-1c23a0568e (extractor rules, cache hits 0)
entities: Amount 1, Clause 5, Contract 1, Location 1, Obligation 1, Organization 4, Product 5
mentions 31, facts 12, SAME_AS 1, REFERS_TO 0, waiting for review 0
  same: ABC Limited = ABC Ltd (layer 4, judge: same name apart from the legal suffix, 1.00, by judge)  [sameas:organization:abc-limited>organization:abc-ltd]
left out by the checker: 0
  unresolved reference: ACME-SUPPLY@2: 'Annex A' points at nothing in the corpus
  unresolved reference: ACME-SUPPLY@2: 'Policy 4.2' points at nothing in the corpus
  unresolved reference: ACME-SUPPLY@2: 'Annex B' points at nothing in the corpus
integrity: ok (4 rules)
communities: 1 built, 6 entities grouped
```

**Reproduce**

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/flow/queries/counts.cypher
```

**Output**

Node counts by label:

<!-- output: s6-counts-out -->
```text
label, nodes
"Chunk", 13
"Community", 1
"Document", 2
"Entity", 19
"Figure", 1
"Mention", 31
"Section", 9
"Table", 2
```

The whole graph in Neo4j Browser: documents (blue), sections, chunks (yellow), mentions, entities (purple) and the community (red):

<!-- graph:begin -->
**In the graph**

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../images/flow/flow-knowledge-graph-dark.png">
    <img src="../images/flow/flow-knowledge-graph-light.png" alt="Neo4j Browser graph of everything stored. Blue document nodes, gray sections, yellow chunks, small gray mentions, purple entities and a red community node, joined by their relationships." width="700">
  </picture>
</p>

The whole stored graph at once: documents, sections, chunks, mentions, entities, facts and the community. Query `examples/flow/queries/view-knowledge-graph.cypher`; counted from it:

<!-- output: view-counts-knowledge-graph -->
```text
Nodes drawn: 75
  Mention        31
  Entity         19
  Chunk          13
  Section         9
  Document        2
  Community       1
Relationships drawn: 99
  HAS_MENTION    31
  RESOLVES_TO    31
  HAS_CHUNK      13
  HAS_SECTION     9
  HAS_CLAUSE      6
  IN_COMMUNITY    6
  PARTY_TO        2
  SAME_AS         1
```
<!-- graph:end -->

**Proof**

- Code: `src/kg_poc/adapters/neo4j_entities.py`, `src/kg_poc/adapters/neo4j_docint.py`
- Test: `tests/integration/test_neo4j_adapters.py`

## Step 2: Vector index

Each chunk is turned into a vector and stored with the name of the model that made it, in a Neo4j vector index. The embedder is `all-MiniLM-L6-v2` with the local models (`./run.sh models`); these captures use the offline fallback, a hashing embedder that matches words, not meaning. An Ollama embedding model can be set with `KG_EMBED_MODEL`.

**Input**

One chunk, the notice-period clause of the contract (the where-am-I line and text are in the earlier chunk listings).

**Reproduce**

```bash
./run.sh docs index
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/flow/queries/indexes.cypher
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/flow/queries/vector-index.cypher
./run.sh docs search "notice period" --mode vector --limit 3
```

**Output**

The embedding run:

<!-- output: s6-index -->
```text
embedded 13 chunks with hashing-256 (256 dimensions); 0 hidden chunks left out
```

The vector and full-text indexes in Neo4j:

<!-- output: s6-indexes-out -->
```text
name, type, on, state
"chunk_text", "FULLTEXT", ["Chunk"], "ONLINE"
"chunk_vec", "VECTOR", ["Chunk"], "ONLINE"
"entity_names", "FULLTEXT", ["Entity"], "ONLINE"
```

What is stored on a chunk:

<!-- output: s6-vector-cypher -->
```text
chunk, model, dimensions, first_values
"ACME-SUPPLY@2:c003", "hashing-256", 256, [0.0, -0.126, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]
```

A vector search:

<!-- output: s6-vector-search -->
```text
note: asking as 'analyst' as stated (not verified; offline and development use). Sign in with ./run.sh auth login for a checked identity.
3 result(s) for 'notice period' (vector)
1. ACME-SUPPLY@2 p.1  <Acme Supply Agreement > 3. Notice period (page 1)>  score 0.6624
   Either party may end this agreement with 90 days written notice. Notice is given to the contract owner named in Annex A.
2. VENDOR-RISK-REVIEW@1 p.3  <Vendor Risk Review > Vendor risk review > 3. Spend by region (page 3)>  score 0.5658
   ADDENDUM 3 TO THE SUPPLY AGREEMENT  Renewal notice must be given 90 days before expiry. Late notice renews the contract 
3. ACME-SUPPLY@2 p.1  <Acme Supply Agreement > 1. Parties (page 1)>  score 0.5000
   This agreement is made between Acme Corp ("the Customer") and ABC Limited ("the Supplier"). It covers the supply of Widg
```

> The hashing embedder shares words, not meaning: a question phrased with other words can miss. The local embedding model of `./run.sh models` matches meaning.

<!-- graph:begin -->
**In the graph**

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../images/flow/flow-vector-dark.png">
    <img src="../images/flow/flow-vector-light.png" alt="Neo4j Browser graph. Four yellow chunk nodes hang from gray section nodes and blue document nodes." width="700">
  </picture>
</p>

The four chunks the vector index finds nearest to one chunk, each on the section and document it belongs to. Query `examples/flow/queries/view-vector.cypher`; counted from it:

<!-- output: view-counts-vector -->
```text
Nodes drawn: 8
  Chunk           4
  Section         3
  Document        1
Relationships drawn: 7
  HAS_CHUNK       4
  HAS_SECTION     3
```
<!-- graph:end -->

**Proof**

- Code: `src/kg_poc/docint/search/embedding.py`, `src/kg_poc/docint/search/indexing.py`
- Test: `tests/unit/test_docint_search.py`

## Step 3: Provenance and versions

Every document is a version with valid dates, and every chunk keeps its page, box and where-am-I line. A question can ask what was true on a date, and an answer cites the version it used.

**Input**

What `docs ingest` stored:

<!-- output: s4-ingest -->
```text
documents read: 2, sent to review: 0
  ACME-SUPPLY@2          markdown valid 2026-07-01 to now            5 sections, 6 chunks, 1 artifacts
  VENDOR-RISK-REVIEW@1   pdf   valid 2026-11-01 to now            4 sections, 7 chunks, 2 artifacts
  note: acme-supply-agreement-v2.md: masked 1 email, 1 phone before indexing (the source file is unchanged)
store: Document 2, Section 9, Chunk 13, Table 2, Figure 1, Form 0, NEXT 11
integrity: ok (4 rules)
```

**Reproduce**

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/flow/queries/provenance.cypher
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/flow/queries/documents.cypher
./run.sh docs show --as-of 2026-06-01
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/flow/queries/chunks.cypher
```

**Output**

The scanned addendum's chunk with its document, valid date, page and box:

<!-- output: s6-provenance-cypher -->
```text
document, valid_from, section, page, box, text
"VENDOR-RISK-REVIEW@1", "2026-11-01", "3. Spend by region", 3, [0.09, 0.1269, 0.7149, 0.1528], "ADDENDUM 3 TO THE SUPPLY AGREEMENT

Renewal notice must be given 90 days before expiry. Late notice renews the contract for one year."
```

The documents with their valid dates:

<!-- output: s6-documents-cypher -->
```text
id, type, parser, valid_from, valid_to, sha256
"ACME-SUPPLY@2", "markdown", "markdown", "2026-07-01", NULL, "3e54c8af301f"
"VENDOR-RISK-REVIEW@1", "pdf", "pdf", "2026-11-01", NULL, "d7cff0c0ce44"
```

The same corpus as of two dates; the contract is not yet valid in June:

<!-- output: s6-asof -->
```text
$ ./run.sh docs show --as-of 2026-06-01
documents valid on 2026-06-01: 0

$ ./run.sh docs show --as-of 2026-12-01
documents valid on 2026-12-01: 2
  ACME-SUPPLY@2          Acme Supply Agreement  (valid 2026-07-01 to now)
  VENDOR-RISK-REVIEW@1   Vendor Risk Review  (valid 2026-11-01 to now)
```

The PDF's chunks with their where-am-I lines:

<!-- output: s6-chunks-cypher -->
```text
chunk, kind, page, where_am_i
"VENDOR-RISK-REVIEW@1:c001", "text", 1, "Vendor Risk Review > Vendor risk review (page 1)"
"VENDOR-RISK-REVIEW@1:c002", "text", 1, "Vendor Risk Review > Vendor risk review > 1. Vendors in scope (page 1)"
"VENDOR-RISK-REVIEW@1:c003", "table_summary", 1, "Vendor Risk Review > Vendor risk review > 2. Spend by vendor (page 1)"
"VENDOR-RISK-REVIEW@1:c004", "text", 1, "Vendor Risk Review > Vendor risk review > 2. Spend by vendor (page 1)"
"VENDOR-RISK-REVIEW@1:c005", "text", 2, "Vendor Risk Review > Vendor risk review > 3. Spend by region (page 2)"
"VENDOR-RISK-REVIEW@1:c006", "figure_summary", 2, "Vendor Risk Review > Vendor risk review > 3. Spend by region (page 2)"
"VENDOR-RISK-REVIEW@1:c007", "text", 3, "Vendor Risk Review > Vendor risk review > 3. Spend by region (page 3)"
```

<!-- graph:begin -->
**In the graph**

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../images/flow/flow-provenance-dark.png">
    <img src="../images/flow/flow-provenance-light.png" alt="Neo4j Browser graph. One yellow chunk node joined to its gray section node and its blue document node." width="700">
  </picture>
</p>

The trail from one chunk back to its section and the exact document version that holds it. Query `examples/flow/queries/view-provenance.cypher`; counted from it:

<!-- output: view-counts-provenance -->
```text
Nodes drawn: 3
  Chunk           1
  Document        1
  Section         1
Relationships drawn: 2
  HAS_CHUNK       1
  HAS_SECTION     1
```
<!-- graph:end -->

**Proof**

- Code: `src/kg_poc/adapters/neo4j_docint.py`, `src/kg_poc/docint/model.py`
- Test: `tests/integration/test_neo4j_adapters.py`

## Step 4: Keyword index

A full-text index finds the exact word, which is what a clause number or a product code needs and a vector search can miss.

**Input**

The word `notice`.

**Reproduce**

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/flow/queries/keyword.cypher
./run.sh docs search "notice period" --mode keyword --limit 3
```

**Output**

The index queried directly:

<!-- output: s6-keyword-cypher -->
```text
chunk, score, text
"ACME-SUPPLY@2:c004", 2.05, "Either party may end this agreement with 90 days written notice. Notic"
"VENDOR-RISK-REVIEW@1:c007", 1.04, "ADDENDUM 3 TO THE SUPPLY AGREEMENT

Renewal notice must be given 90 da"
```

The same through the CLI:

<!-- output: s6-keyword-search -->
```text
note: asking as 'analyst' as stated (not verified; offline and development use). Sign in with ./run.sh auth login for a checked identity.
2 result(s) for 'notice period' (keyword)
1. ACME-SUPPLY@2 p.1  <Acme Supply Agreement > 3. Notice period (page 1)>  score 3.1546
   Either party may end this agreement with 90 days written notice. Notice is given to the contract owner named in Annex A.
2. VENDOR-RISK-REVIEW@1 p.3  <Vendor Risk Review > Vendor risk review > 3. Spend by region (page 3)>  score 1.0428
   ADDENDUM 3 TO THE SUPPLY AGREEMENT  Renewal notice must be given 90 days before expiry. Late notice renews the contract 
```

<!-- graph:begin -->
**In the graph**

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../images/flow/flow-keyword-dark.png">
    <img src="../images/flow/flow-keyword-light.png" alt="Neo4j Browser graph. Yellow chunk nodes hang from gray section nodes and blue document nodes." width="700">
  </picture>
</p>

The chunks the keyword index ranks highest for notice (at most three), with their sections and documents. Query `examples/flow/queries/view-keyword.cypher`; counted from it:

<!-- output: view-counts-keyword -->
```text
Nodes drawn: 6
  Chunk           2
  Document        2
  Section         2
Relationships drawn: 4
  HAS_CHUNK       2
  HAS_SECTION     2
```
<!-- graph:end -->

**Proof**

- Code: `src/kg_poc/docint/search/retrievers.py`, `src/kg_poc/docint/search/memory_index.py`
- Test: `tests/unit/test_docint_search.py`

<!-- stage-graph:begin -->
## In the graph

| Step | Picture | Nodes drawn | Relationships drawn |
|---|---|---|---|
| 1. Knowledge graph | `flow-knowledge-graph` | 75 | 99 |
| 2. Vector index | `flow-vector` | 8 | 7 |
| 3. Provenance and versions | `flow-provenance` | 3 | 2 |
| 4. Keyword index | `flow-keyword` | 6 | 4 |
<!-- stage-graph:end -->

## Advantages

- One database holds the graph, the vectors and the text, so one query can mix them and nothing drifts apart.
- Provenance is stored, not computed: every chunk can be traced to a page and a version.
- The same stores run in memory for tests, so the contract tests catch a difference before Neo4j does.

## Limits

- Neo4j Community has no read-only database user, so read-only is enforced per query by the code.
- The hashing embedder of these captures is the offline fallback; `./run.sh models` adds a small local embedding model, and production may want a larger one.
- One database is one failure domain: see the [operations guide](../operations.md#backup-and-restore) for backups.

## Next steps

[Use and operate](07-use-and-operate.md) asks questions of these stores and watches them.
