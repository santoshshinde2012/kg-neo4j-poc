# The entity graph

The corpus (documents, sections, chunks) says where things are written. The entity graph says what the documents talk about: which companies, contracts, clauses, products and obligations exist, who is party to what, and which part of a document points at which other part. Every fact in it keeps a link back to the chunk and the sentence it came from.

Build it after the corpus is stored:

```bash
./run.sh docs ingest
./run.sh docs graph build
./run.sh docs graph show --name "ABC Limited"
./run.sh docs graph review
```

## The ontology comes first

Thirteen classes and six relations, each with a one-line description, are written before any extraction runs (`ONTOLOGY` in `src/kg_poc/docint/graph/ontology.py`). The same text is handed to a model extractor, so a model is told what it may use.

| Classes | Relations |
|---|---|
| Organization, Person, Department, Contract, Clause, Obligation, Policy, Regulation, Product, Project, Location, Amount, Risk | `PARTY_TO`, `SUPPLIES`, `HAS_CLAUSE`, `HAS_OBLIGATION`, `GOVERNED_BY`, `RELATED_TO` with a `type` property taken from a short list |

Anything else is not stored. A catch-all relation with a list of allowed types keeps the graph readable.

## Extraction, then a check

An extractor reads one chunk (with its where-am-I line) and proposes entities and relations, each with a confidence and the sentence that supports it. The checker then removes, and lists with a reason:

- an unknown class or relation, an empty name, a name longer than 80 characters (long text stays in the chunk)
- a relation with a missing endpoint, a wrong direction or a pair the ontology does not allow
- anything with a confidence below 0.5

Between 0.5 and 0.7 the item is kept and marked low confidence; from 0.7 up it is trusted. Hidden chunks (comments, speaker notes, tracked changes) are never read.

Two extractors ship. The default is rule based: it needs no model and gives the same answer every time (company names with a legal suffix, vendors listed in `data/docint/vocabulary.json` or named by a "<Name> supplies <goods>" line, products, projects, amounts, notice and payment periods, risks from a risk register only, and so on). Set `KG_EXTRACT_MODEL` to use a local Ollama model instead; its answers pass through the same checker and are cached on disk by chunk text, extractor and prompt version, so a rebuild after a crash makes no new model calls, and a failed call is never cached.

## Mentions first, entities second

What an extractor saw is stored as a `Mention` (run, chunk, confidence, sentence). Mentions are not written straight into entities. Resolution decides which mentions are the same thing.

| Layer | What it does |
|---|---|
| 1. Exact name | The same name after cleaning case, accents, punctuation and spacing is one entity; "A.B.C. Ltd" and "ABC Ltd" meet here and the other spelling is kept as an alias |
| 2. Strong id | The same tax id or email domain is the same organization, even when the names differ ("ABC Limited" and "ABC Ltd") |
| 3. Candidate pairs | Pairs of similar names with compatible legal suffixes, with the number of neighbors they share |
| 4. Judge | Same stem and compatible suffix is "same"; a conflicting id is "different"; the rest is "unsure". The rule judge runs without a model; any judge with the same interface can replace it |
| 5. Review | "Unsure" pairs wait for a person. Nothing is merged on a guess |

A person's answer (`docs graph decide`) is applied before every other layer and is kept across rebuilds, so the same question is not asked twice.

Entities are never merged destructively. A merge is a `SAME_AS` link (layer, method, confidence, who decided, status), the entity keeps its aliases, and the canonical entity carries the combined mention count. Taking a merge back is one command:

```bash
./run.sh docs graph decide organization:delta-gmbh~organization:delta-logistics-gmbh same
./run.sh docs graph undo "sameas:organization:delta-gmbh>organization:delta-logistics-gmbh"
```

Undo marks the link as undone, records a "different" answer for the pair, and rewrites aliases and counts. No node was deleted, so nothing has to be rebuilt.

## References between parts of the documents

A chunk that says "as per Policy 4.2" or "see Annex B" gets a `REFERS_TO` link to that section. When a policy has several versions, the version that was valid on the date of the referencing document is chosen: the 2026-01 agreement points at version 1 of the policy and the 2026-07 agreement at version 2. A reference that points at nothing (the sample agreement names an "Annex A" that no document contains) is reported by `docs graph build` instead of guessed.

## What is stored in Neo4j

```text
(:Chunk)-[:HAS_MENTION]->(:Mention)-[:RESOLVES_TO]->(:Entity)
(:Entity)-[:SAME_AS {layer, method, confidence, decided_by, status}]->(:Entity)
(:Entity)-[:PARTY_TO|SUPPLIES|HAS_CLAUSE|HAS_OBLIGATION|GOVERNED_BY|RELATED_TO {confidence, sentence, chunk_id, doc_id, run_id}]->(:Entity)
(:Chunk)-[:REFERS_TO {text}]->(:Section)
```

Every fact carries its evidence chunk, the sentence and the run that produced it. A full-text index `entity_names` covers names and aliases. Uniqueness constraints exist on entity and mention ids; Community has no existence constraints, so `docs graph check` enforces the rules in code on both stores:

- every mention points at a chunk that exists and at an entity
- every entity has at least one mention
- every fact has an evidence chunk, a sentence and a confidence
- every `SAME_AS` link joins two entities that exist

When a document is removed or replaced, `docs graph prune` drops the mentions, entities and facts that lost their evidence.

## Is the extraction still good

`data/docint/gold/entities.json` holds a sample of mentions that a person marked right or wrong by reading the documents. After any change to the rules, the prompt or the model:

```bash
./run.sh docs graph eval
```

prints precision and recall per class and exits with 1 when a class falls below the floor in the file (0.9). The sample is 84 marked mentions for the sample corpus, not a benchmark; it should grow with the corpus. A vendor written without a legal suffix, such as "Globex", is found through `data/docint/vocabulary.json`; a change that loses a whole class is caught by the floor.

## Limits

- The rule extractor knows the vocabulary of the sample corpus. A model extractor is how it generalizes; it was tested with a fake model only, not a real one.
- Strong ids are tax ids and email domains. Contract numbers are not read.
- The judge is rule based. A model judge would plug in through the same interface; none is included.
