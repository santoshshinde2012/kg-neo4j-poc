# Graph building: Ontology

Step 1 of 4 in [Graph building](../05-graph-building.md), part 5 of 7 in the [document flow](../README.md). Previous: [Understanding: PII redaction](../04-understanding/04-pii-redaction.md). Next: [Graph building: Entities and relations](02-entities-and-relations.md).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../images/step-graph-building-ontology-dark.svg">
    <img src="../../images/step-graph-building-ontology-light.svg" alt="Where the step sits in its stage: the boxes of the stage side by side, with this one lit. The Graph building stage, step 1 of 4: Ontology." width="760">
  </picture>
</p>

The ontology is the vocabulary: 13 kinds of thing and a short list of relations. Extraction may use only these, and a checker drops anything else. Writing it first is what keeps the graph from filling with invented labels.

Every output below was captured from a real run (`scripts/capture_flow.sh`), and a test checks that this page still matches the saved files.

## Input

- `examples/flow/input`: the chunks of the thread's two files

The chunks the ontology is applied to:

<!-- output: s4-chunking-out -->
```text
VENDOR-RISK-REVIEW@1  Vendor Risk Review  (valid 2026-11-01 to now, parser pdf, sha256 d7cff0c0ce44)
  source access rules (enforced on every question): group:risk, group:procurement, fs-owner:santosh, fs-mode:-rw-r--r--
  c001 p.1 text  <Vendor Risk Review > Vendor risk review (page 1)>
      This review covers the three vendors under the supply agreement. Spend is in USD millions.
  c002 p.1 text  <Vendor Risk Review > Vendor risk review > 1. Vendors in scope (page 1)>
      - ABC Ltd supplies bearings - Globex supplies seals - Orion supplies sensors
  c003 p.1 table_summary  <Vendor Risk Review > Vendor risk review > 2. Spend by vendor (page 1)>
      Table with 3 rows. Columns: Vendor, Region, Spend, Risk. ABC Ltd | EU | 4.5 | Low Globex | US | 3.0 | Medium O
  c004 p.1 text  <Vendor Risk Review > Vendor risk review > 2. Spend by vendor (page 1)>
      Orion carries the highest risk because it is a single source for sensors.
  c005 p.2 text  <Vendor Risk Review > Vendor risk review > 3. Spend by region (page 2)>
      Figure 1 shows the spend in each region. Europe is the largest.
  c006 p.2 figure_summary  <Vendor Risk Review > Vendor risk review > 3. Spend by region (page 2)>
      Chart read from the picture by pairing printed numbers with their labels; check against the image. Data points
  c007 p.3 text  <Vendor Risk Review > Vendor risk review > 3. Spend by region (page 3)>
      ADDENDUM 3 TO THE SUPPLY AGREEMENT  Renewal notice must be given 90 days before expiry. Late notice renews the
```

## Command

```bash
./run.sh docs show --doc VENDOR-RISK-REVIEW@1
uv run python scripts/flow_probe.py ontology
```

## Output

The classes and relations, as they are handed to the extractor:

<!-- output: s5-ontology-out -->
```text
Classes:
- Organization: A company or institution, such as a vendor or the buyer
- Person: A named individual, such as a contact or a signatory
- Department: A team inside the buyer, such as Legal or Procurement
- Contract: A signed agreement between parties
- Clause: A numbered or titled part of a contract or policy
- Obligation: Something a party must do, with its time limit
- Policy: An internal rule set, such as the procurement policy
- Regulation: An external law or standard
- Product: A good or service that is supplied
- Project: A named piece of work that contracts serve
- Location: A place, site or region
- Amount: A sum of money with its currency
- Risk: Something that could go wrong, as listed in a risk register
Relations:
- PARTY_TO (Organization -> Contract): The organization signed the contract
- SUPPLIES (Organization -> Product): The organization supplies the product
- HAS_CLAUSE (Contract|Policy -> Clause): The contract or policy contains the clause
- HAS_OBLIGATION (Clause -> Obligation): The clause imposes the obligation
- GOVERNED_BY (Contract -> Policy|Regulation): The contract follows the policy or regulation
- RELATED_TO (Organization|Person|Department|Contract|Clause|Obligation|Policy|Regulation|Product|Project|Location|Amount|Risk -> Organization|Person|Department|Contract|Clause|Obligation|Policy|Regulation|Product|Project|Location|Amount|Risk): Any other link; its type property says which
RELATED_TO needs a type from: located_in, owns, part_of, mitigates, costs, listed_in, works_for, refers_to
```

## In the graph

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../images/flow/flow-schema-dark.png">
    <img src="../../images/flow/flow-schema-light.png" alt="Neo4j Browser schema graph with one node for each label: Document, Section, Chunk, Table, Figure, Mention, Entity, Community and GraphRun, joined by arrows named after the relationship types." width="760">
  </picture>
</p>

The ontology as the database holds it: one node for each label and one arrow for each relationship type. Query `examples/flow/queries/view-schema.cypher`:

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/flow/queries/view-schema.cypher
uv run python scripts/view_counts.py examples/flow/queries/view-schema.cypher
```

What the picture draws, counted from the same query:

<!-- output: view-counts-schema -->
```text
Nodes drawn: 9
  Chunk             1
  Community         1
  Document          1
  Entity            1
  Figure            1
  GraphRun          1
  Mention           1
  Section           1
  Table             1
Relationships drawn: 15
  SUMMARIZES        2
  HAS_CHUNK         1
  HAS_CLAUSE        1
  HAS_FIGURE        1
  HAS_MENTION       1
  HAS_OBLIGATION    1
  HAS_SECTION       1
  HAS_TABLE         1
  IN_COMMUNITY      1
  NEXT              1
  PARTY_TO          1
  RESOLVES_TO       1
  SAME_AS           1
  SUPPLIES          1
```

To open it in Neo4j Browser yourself, follow [the views guide](../../graph-views.md).

## What to notice

- Each class has a one-line meaning so a model or a rule knows what belongs there.
- `RELATED_TO` needs a type from a short list, so a vague link is still labeled.
- A candidate fact that uses a class or relation not listed here is removed, and the count appears in the build output.

## Limits

- The ontology is small and written for appliance and vendor contracts. A new domain needs its own list.

## Proof

- Code: `src/kg_poc/docint/graph/ontology.py`, `src/kg_poc/docint/graph/checker.py`
- Test: `tests/unit/test_docint_graph.py`

Back to the stage guide: [Graph building](../05-graph-building.md). All steps: [the document flow](../README.md).
