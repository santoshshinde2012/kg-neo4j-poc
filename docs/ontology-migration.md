# Ontology migration: from RELATED_TO {type: 'located_in'} to LOCATED_IN

A live graph has readers: the answer paths, the Cypher guard, the golden questions and every cited chunk. Changing the
ontology under them can break an answer without any error. This page shows one change made safely, end to end, on the
made-up sample corpus and Neo4j Community edition.

**The change.** In ontology `docint/1`, a site inside a region is a generic fact,
`(:Entity)-[:RELATED_TO {type: 'located_in'}]->(:Entity)`. In `docint/2` it is its own relation,
`(:Entity)-[:LOCATED_IN]->(:Entity)`, allowed only from a `Location` to a `Location`. The sample corpus has two such
facts (the Orion site in the EU, in two contracts) and one other `RELATED_TO` fact (`costs`) that must not be touched.

## Run it

```bash
./run.sh up             # if Neo4j is not running yet
./run.sh migrate-demo   # rebuilds the document graph, then runs the seven steps below (about a minute)
```

Step 1 replaces the corpus and the document graph of the database it points at with the sample documents, so run it
on the demo database, not on one you want to keep. The command prints every step and a `PASS` or `FAIL` line for each check, and exits 1 if any check fails. The golden
answers of both versions are saved in `.state/migration/golden-v1.json` and `golden-v2.json` (ignored by git).

## The seven steps

| Step | What happens | What proves it |
|---|---|---|
| 1. Baseline | ingest, index and build the graph under `docint/1`; ask the golden questions in `data/docint/gold/answers.json` (now with a location question) and save each answer with its cited chunk ids | `golden questions on docint/1: 44 of 44 as expected`; the evidence guard before |
| 2. Expand | `docint/2` adds `LOCATED_IN` beside the old shape; the extraction prompt is generated from the ontology, so it changes with it, and each extractor's prompt version names the ontology (`rules-4` becomes `rules-4+docint/2`) so a cache never mixes the two; a fact read under `docint/2` carries `ontology_version: docint/2` | the changed prompt lines and a preview fact |
| 3. Backfill | one statement, `CALL (a, old, b) { MERGE ... SET new += properties(old) ... DELETE old } IN TRANSACTIONS OF 1 ROWS ON ERROR CONTINUE REPORT STATUS`, run twice | run 1: `migrated 2, skipped 0, failed 0 (in 2 batches)`; run 2: `migrated 0, already migrated 2` |
| 4. Dual read | the answer path and the Cypher guard accept both shapes, and both read as "is located in" | the location facts as the readers see them |
| 5. Prove | the golden questions on `docint/2` against the saved `docint/1` answers, field by field (rung, path, pass, cited chunk ids, text) | `expected differences: none`; identical cited chunk ids; the evidence guard after |
| 6. Switch and roll back | the pointer node `(:OntologyPointer {id: 'docint'})` moves to `docint/2`, back to `docint/1`, and forward again | the answers are the same after the rollback |
| 7. Contract | the old shape is gone, the pointer turns the dual read off and retires `docint/1` | `LOCATED_IN` alone finds every place; switching back is refused |

The **evidence guard** counts every fact that has no chunk id, no sentence, or a chunk id that no `Chunk` node has. It
must be zero before and after, with the same number of facts and the same chunk behind every location fact.

The backfill is safe to rerun: it MERGEs the new relation on the fact id before it deletes the old one, so a second run,
or a run that stopped half way, never makes a copy. It copies every property of the old relation (the chunk id, the
sentence, the confidence and the rest), then sets `ontology_version: docint/2` and `migrated_from: RELATED_TO`. An
old-shape fact whose endpoints do not fit `LOCATED_IN` (an `Organization`, say) is counted as skipped and left alone.

## Rolling back

Before the contract step every reader accepts both shapes, so rolling back is moving the pointer back; no data changes.
After the contract the old shape and the dual read are gone, and the pointer refuses `docint/1`. Going back from there
is a new forward migration (`LOCATED_IN` back to `RELATED_TO`), written, tested and run like this one.

## Limits

- The pointer is demo state: it lives in one node that only the migration steps read and write. The app's readers
  accept both shapes until the old branch of `fact_verb` is removed.
- The counting queries sort their rows by name and then by chunk id. Without the second key, two chunks of one
  contract tie on the name, and which one an answer cites depends on how the database scans; the golden comparison
  then flags a change the migration never made.
- The pointer is read by the migration steps. `./run.sh docs graph build` still builds under `docint/1`; making
  `docint/2` the build default (and deleting the old-shape branch of `fact_verb` in `docint/qa/handlers.py`) is the
  code half of the contract step.
- Community edition only. Enterprise has graph types, database aliases and property existence constraints that could
  enforce the new shape or swap databases at the switch; none of them is used here.

## Where it lives

| Part | File |
|---|---|
| The two ontology versions | `src/kg_poc/docint/graph/ontology.py` (`ONTOLOGY`, `ONTOLOGY_V2`, `ONTOLOGIES`) |
| Pointer, reports, golden comparison, in-memory migration | `src/kg_poc/docint/graph/migration.py` |
| The Neo4j backfill, guard and pointer | `src/kg_poc/adapters/neo4j_migration.py` |
| The demo | `src/kg_poc/migrate_demo.py` |
| Tests | `test_ontology_migration.py` (unit, in memory), `test_ontology_migration_neo4j.py` (integration), and the shared contract in `tests/contracts/ontology_migration_contract.py`: idempotency, property copy, skipped facts and the evidence guard |
