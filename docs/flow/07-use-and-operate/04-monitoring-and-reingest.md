# Use and operate: Monitoring and re-ingest

Step 4 of 4 in [Use and operate](../07-use-and-operate.md), part 7 of 7 in the [document flow](../README.md). Previous: [Use and operate: Business users](03-business-users.md). Next: [one PDF into a knowledge graph](../../one-pdf-journey.md), the same flow in thirteen stages.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../images/step-use-and-operate-monitoring-and-reingest-dark.svg">
    <img src="../../images/step-use-and-operate-monitoring-and-reingest-light.svg" alt="Where the step sits in its stage: the boxes of the stage side by side, with this one lit. The Use and operate stage, step 4 of 4: Monitoring and re-ingest." width="760">
  </picture>
</p>

Metrics, the gap log and the audit trail show how the system is doing. Re-ingest compares a folder with what is stored by file hash and reads again only what changed, then rebuilds the graph, communities and indexes.

Every output below was captured from a real run (`scripts/capture_flow.sh`), and a test checks that this page still matches the saved files.

## Input

- `examples/flow/input`: the unchanged folder, and a changed copy of the contract with the notice edited from 90 to 60 days

## Command

```bash
./run.sh docs metrics
./run.sh docs gaps
./run.sh docs reingest examples/flow/input --dry-run
./run.sh docs reingest CHANGED_COPY --dry-run
```

## Output

Metrics after the questions of this guide:

<!-- output: s7-metrics -->
```text
Operations metrics

  documents stored        2
  parse failures          0 of 2 files read
    by file type          none
  files in review         0 (from the last ingest)
  freshness               0.0 days since the last ingest
  questions               10
    answered              7 (70%)
    partial               1 (10%)
    declined              2 (20%)
  thumbs-up rate          100%
  p95 answer time         1329.5 ms
  cost per 1,000 pages    $0.039078 (compute time at an assumed $0.10 per hour)
  cost per question       $0.00001954 (ingest compute spread over the questions asked)
  graph health            Entity 19, Canonical 18, Mention 31, SAME_AS 1, Fact 12, REFERS_TO 0, Review 0
    duplicate-looking     0
    super nodes           0 (more than 50 facts)
    no evidence           0 entities with no mention
```

The gap log: three entries for the same question, one reported by a person:

<!-- output: s7-gaps -->
```text
Gap review for the last 7 days: 3 gap(s), 3 open

    2  not in the documents
    1  reported by a person

Asked more than once (add or fix a document):
  3x  what is the penalty for late delivery?

Items:
  G0001  [not in the documents]  What is the penalty for late delivery?
  G0002  [not in the documents]  What is the penalty for late delivery?
  G0003  [reported by a person]  What is the penalty for late delivery?
```

Re-ingest on the unchanged folder reads nothing:

<!-- output: s7-reingest-same -->
```text
would read 0 file(s): 0 new, 0 changed; 2 unchanged
```

Re-ingest on a copy with one edit reads one file:

<!-- output: s7-reingest-changed -->
```text
$ diff examples/flow/input/acme-supply-agreement-v2.md <copy with one edit>
20c20
< Either party may end this agreement with 90 days written notice. Notice is given to the contract owner named in
---
> Either party may end this agreement with 60 days written notice. Notice is given to the contract owner named in

$ ./run.sh docs reingest <copy> --dry-run
would read 1 file(s): 0 new, 1 changed; 1 unchanged
  changed  acme-supply-agreement-v2.md  (ACME-SUPPLY@2)
```

## In the graph

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../images/flow/flow-monitoring-dark.png">
    <img src="../../images/flow/flow-monitoring-light.png" alt="Neo4j Browser graph. Blue document nodes, one for each loaded document version, and light blue graph run nodes." width="760">
  </picture>
</p>

The records that monitoring and re-ingest read: one document node for each version loaded, and the build runs. Query `examples/flow/queries/view-monitoring.cypher`:

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/flow/queries/view-monitoring.cypher
uv run python scripts/view_counts.py examples/flow/queries/view-monitoring.cypher
```

What the picture draws, counted from the same query:

<!-- output: view-counts-monitoring -->
```text
Nodes drawn: 3
  Document        2
  GraphRun        1
Relationships drawn: 0
```

To open it in Neo4j Browser yourself, follow [the views guide](../../graph-views.md).

## What to notice

- A question asked three times that the documents cannot answer is the system's to-do list: add or fix a document.
- Re-ingest is safe to repeat: unchanged files are skipped by hash, so running it twice does nothing the second time.
- Both runs are dry runs, so the guide leaves the data as it was. Drop `--dry-run` to apply.

## Limits

- Re-ingest is manual or scheduled by you; there is no file watcher.
- Metrics are local counts, not an observability stack. See [production readiness](../../production-readiness.md).

## Proof

- Code: `src/kg_poc/docint/ops/metrics.py`, `src/kg_poc/docint/ops/reingest.py`, `src/kg_poc/docint/ops/gaps.py`
- Test: `tests/unit/test_docint_stages.py`

Back to the stage guide: [Use and operate](../07-use-and-operate.md). All steps: [the document flow](../README.md).
