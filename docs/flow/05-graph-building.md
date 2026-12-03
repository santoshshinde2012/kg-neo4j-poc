# Graph building

Part 5 of 7 in the [document flow](README.md). Previous: [Understanding](04-understanding.md). Next: [Knowledge stores](06-knowledge-stores.md).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../images/flow-graph-building-dark.svg">
    <img src="../images/flow-graph-building-light.svg" alt="Stage diagram: masked chunks pass through the ontology, entities and relations, entity resolution and communities and reports, and produce the entity graph." width="760">
  </picture>
</p>

Graph building reads the stored chunks and builds the entity graph: what things exist, how they connect, which
names are the same thing, and which things belong together. The ontology is written first and limits what extraction
may produce. Run it with `./run.sh docs graph build`; the Neo4j Browser snapshots below show the result in the live
database.

Every output below was captured from a real run on the sample (`scripts/capture_flow.sh`), and a test checks that this page still matches the saved files.

<!-- stage-facts:begin -->
- **In:** The chunks in Neo4j.
- **Out:** Entities and relations with their evidence, merges that can be undone, and communities.
- **Command:** `./run.sh docs graph build`
<!-- stage-facts:end -->

## The step guides

<!-- steps:begin -->
Each box has its own guide, with a real input, the exact command, the real output and the proof:

| Step | Guide | What it shows |
|---|---|---|
| 1 | [Ontology](05-graph-building/01-ontology.md) | The ontology is the vocabulary: 13 kinds of thing and a short list of relations. |
| 2 | [Entities and relations](05-graph-building/02-entities-and-relations.md) | The extractor finds mentions in each chunk, the checker removes anything the ontology does not allow, and each fact keeps the sentence and chunk that support it. |
| 3 | [Entity resolution](05-graph-building/03-entity-resolution.md) | The same thing written two ways is merged in layers: exact ids, normalized names, then a judge for the rest, with a review queue for pairs it cannot decide. |
| 4 | [Communities and reports](05-graph-building/04-communities-and-reports.md) | Entities that link to each other are grouped (Leiden, in Neo4j Graph Data Science) and each group gets a short report. |
<!-- steps:end -->

## Step 1: Ontology

The ontology is the vocabulary: 13 kinds of thing and a short list of relations, each with a one-line description. Extraction may use only these, and a checker drops anything else.

**Input**

The chunks from the previous stage (the where-am-I line and text of the PDF's chunks):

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

**Reproduce**

```bash
uv run python scripts/flow_probe.py ontology
```

**Output**

The classes and relations:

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

<!-- graph:begin -->
**In the graph**

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../images/flow/flow-schema-dark.png">
    <img src="../images/flow/flow-schema-light.png" alt="Neo4j Browser schema graph with one node for each label: Document, Section, Chunk, Table, Figure, Mention, Entity, Community and GraphRun, joined by arrows named after the relationship types." width="700">
  </picture>
</p>

The ontology as the database holds it: one node for each label and one arrow for each relationship type. Query `examples/flow/queries/view-schema.cypher`; counted from it:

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
<!-- graph:end -->

**Proof**

- Code: `src/kg_poc/docint/graph/ontology.py`, `src/kg_poc/docint/graph/checker.py`
- Test: `tests/unit/test_docint_graph.py`

## Step 2: Entities and relations

The extractor finds mentions in each chunk, the checker removes anything the ontology does not allow, and each fact keeps the sentence and chunk that support it. The default extractor is rule-based; an Ollama model can be set with `KG_EXTRACT_MODEL`.

**Input**

The chunks stored by `docs ingest`:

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

**Reproduce**

```bash
./run.sh docs graph build
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/flow/queries/entities.cypher
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/flow/queries/relations.cypher
```

**Output**

The build summary:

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

The entities that remain after resolution:

<!-- output: s5-entities-out -->
```text
type, name, mentions
"Amount", "USD 10,000", 1
"Clause", "Acme Supply Agreement: Approval and vendor list", 1
"Clause", "Acme Supply Agreement: Delivery", 1
"Clause", "Acme Supply Agreement: Notice period", 1
"Clause", "Acme Supply Agreement: Parties", 1
"Clause", "Acme Supply Agreement: Products and price", 2
"Contract", "Acme Supply Agreement", 6
"Location", "EU", 1
"Obligation", "90 days written notice", 1
"Organization", "ABC Ltd", 3
"Organization", "Acme Corp", 1
"Organization", "Globex", 2
"Organization", "Orion", 3
"Product", "Sensor-Y", 2
"Product", "Widget-X", 2
"Product", "bearings", 1
"Product", "seals", 1
"Product", "sensors", 1
```

The relations between them:

<!-- output: s5-relations-out -->
```text
relation, source, target
"HAS_CLAUSE", "Acme Supply Agreement", "Acme Supply Agreement: Approval and vendor list"
"HAS_CLAUSE", "Acme Supply Agreement", "Acme Supply Agreement: Delivery"
"HAS_CLAUSE", "Acme Supply Agreement", "Acme Supply Agreement: Notice period"
"HAS_CLAUSE", "Acme Supply Agreement", "Acme Supply Agreement: Parties"
"HAS_CLAUSE", "Acme Supply Agreement", "Acme Supply Agreement: Products and price"
"HAS_CLAUSE", "Acme Supply Agreement", "Acme Supply Agreement: Products and price"
"HAS_OBLIGATION", "Acme Supply Agreement: Notice period", "90 days written notice"
"PARTY_TO", "ABC Limited", "Acme Supply Agreement"
"PARTY_TO", "Acme Corp", "Acme Supply Agreement"
"SUPPLIES", "ABC Ltd", "bearings"
"SUPPLIES", "Globex", "seals"
"SUPPLIES", "Orion", "sensors"
```

The lexical graph of the PDF (Document, Section, Chunk, Table, Figure) in Neo4j Browser:

> Organizations are found by a legal suffix, by a name in `data/docint/vocabulary.json` (so Globex and Orion are organizations without one), or by a "<Name> supplies <goods>" line. A list is read as Risk entities only inside a risk register. The vocabulary is a hand-kept list: a vendor that is in neither the list nor such a line is missed. A model-based extractor would do better; it is tested with a fake post only.

<!-- graph:begin -->
**In the graph**

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../images/flow/flow-entity-graph-dark.png">
    <img src="../images/flow/flow-entity-graph-light.png" alt="Neo4j Browser graph of purple entity nodes joined by arrows named after the relation, such as PARTY_TO, SUPPLIES and HAS_OBLIGATION." width="700">
  </picture>
</p>

The facts between entities: who is party to what, what supplies what, what carries which clause or obligation. Query `examples/flow/queries/view-entity-graph.cypher`; counted from it:

<!-- output: view-counts-entity-graph -->
```text
Nodes drawn: 15
  Entity           15
Relationships drawn: 13
  HAS_CLAUSE        6
  SUPPLIES          3
  PARTY_TO          2
  HAS_OBLIGATION    1
  SAME_AS           1
```
<!-- graph:end -->

**Proof**

- Code: `src/kg_poc/docint/graph/extractors/rules.py`, `src/kg_poc/docint/graph/service.py`
- Test: `tests/unit/test_docint_graph.py`

## Step 3: Entity resolution

The same thing written two ways is merged in layers: exact ids, normalized names, then a judge that decides on the rest, with a review queue for pairs it cannot decide. Nothing is deleted: a merge is a SAME_AS link that can be undone.

**Input**

The entities before reading the merge. The contract says `ABC Limited`; the PDF says `ABC Ltd`:

<!-- output: s5-entities-out -->
```text
type, name, mentions
"Amount", "USD 10,000", 1
"Clause", "Acme Supply Agreement: Approval and vendor list", 1
"Clause", "Acme Supply Agreement: Delivery", 1
"Clause", "Acme Supply Agreement: Notice period", 1
"Clause", "Acme Supply Agreement: Parties", 1
"Clause", "Acme Supply Agreement: Products and price", 2
"Contract", "Acme Supply Agreement", 6
"Location", "EU", 1
"Obligation", "90 days written notice", 1
"Organization", "ABC Ltd", 3
"Organization", "Acme Corp", 1
"Organization", "Globex", 2
"Organization", "Orion", 3
"Product", "Sensor-Y", 2
"Product", "Widget-X", 2
"Product", "bearings", 1
"Product", "seals", 1
"Product", "sensors", 1
```

**Reproduce**

```bash
./run.sh docs graph show --name "ABC Limited"
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/flow/queries/same-as.cypher
```

**Output**

The SAME_AS link, from Neo4j:

<!-- output: s5-sameas-out -->
```text
from_name, to_name, layer, confidence
"ABC Limited", "ABC Ltd", 4, 1.0
```

The entity with its alias and the fact it supports, from the CLI:

<!-- output: s5-resolution-out -->
```text
ABC Ltd  [Organization]  organization:abc-ltd
  also written as: ABC Limited
  3 mentions, confidence 0.90
  -[PARTY_TO]-> Acme Supply Agreement  (0.90, c001 of ACME-SUPPLY@2)  "This agreement is made between Acme Corp ("the Customer") and ABC Limited ("the "
  -[SUPPLIES]-> bearings  (0.60, c002 of VENDOR-RISK-REVIEW@1)  "- ABC Ltd supplies bearings"
```

The mentions in both documents that resolve to the merged organization, in Neo4j Browser:

All the facts between entities in Neo4j Browser:

<!-- graph:begin -->
**In the graph**

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../images/flow/flow-resolution-dark.png">
    <img src="../images/flow/flow-resolution-light.png" alt="Neo4j Browser graph. Gray mention nodes in two documents point with RESOLVES_TO to two purple entity nodes for ABC Ltd and ABC Limited, which are joined by SAME_AS." width="700">
  </picture>
</p>

The mentions in both documents merged into one organization, with the SAME_AS link between its two names. Query `examples/flow/queries/view-resolution.cypher`; counted from it:

<!-- output: view-counts-resolution -->
```text
Nodes drawn: 13
  Chunk           3
  Mention         3
  Section         3
  Document        2
  Entity          2
Relationships drawn: 13
  HAS_CHUNK       3
  HAS_MENTION     3
  HAS_SECTION     3
  RESOLVES_TO     3
  SAME_AS         1
```
<!-- graph:end -->

**Proof**

- Code: `src/kg_poc/docint/graph/resolution/layers.py`, `src/kg_poc/docint/graph/resolution/names.py`
- Test: `tests/unit/test_docint_graph.py`

## Step 4: Communities and reports

Entities that link to each other are grouped (Leiden, in Neo4j Graph Data Science) and each group gets a short report. Whole-collection questions are answered from these reports.

**Input**

The relations that join entities:

<!-- output: s5-relations-out -->
```text
relation, source, target
"HAS_CLAUSE", "Acme Supply Agreement", "Acme Supply Agreement: Approval and vendor list"
"HAS_CLAUSE", "Acme Supply Agreement", "Acme Supply Agreement: Delivery"
"HAS_CLAUSE", "Acme Supply Agreement", "Acme Supply Agreement: Notice period"
"HAS_CLAUSE", "Acme Supply Agreement", "Acme Supply Agreement: Parties"
"HAS_CLAUSE", "Acme Supply Agreement", "Acme Supply Agreement: Products and price"
"HAS_CLAUSE", "Acme Supply Agreement", "Acme Supply Agreement: Products and price"
"HAS_OBLIGATION", "Acme Supply Agreement: Notice period", "90 days written notice"
"PARTY_TO", "ABC Limited", "Acme Supply Agreement"
"PARTY_TO", "Acme Corp", "Acme Supply Agreement"
"SUPPLIES", "ABC Ltd", "bearings"
"SUPPLIES", "Globex", "seals"
"SUPPLIES", "Orion", "sensors"
```

**Reproduce**

```bash
./run.sh docs graph communities --full
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/flow/queries/communities.cypher
```

**Output**

The communities and their reports:

<!-- output: s5-communities-out -->
```text
communities: 1 built, 6 entities grouped
  C001    6 entities  Acme Supply Agreement / Acme Corp  [ACME-SUPPLY@2]
       6 linked entities across 1 document(s) (Acme Supply Agreement). Main entities: Acme Supply Agreement (Contract), Acme Corp (Organization). Links: 5 HAS_CLAUSE, 1 PARTY_TO. Evidence: This agreement is made between Acme Corp ("the Customer") and ABC Limited ("the Supplier"). Evidence: The Supplier delivers the products below at these unit prices.
```

As stored in Neo4j:

<!-- output: s5-communities-cypher -->
```text
community, title, entities
"C001", "Acme Supply Agreement / Acme Corp", 6
```

The community and its entities in Neo4j Browser:

> Only one community forms on two documents; on a larger corpus there are more. Leiden runs in Neo4j Graph Data Science (the Community edition bundled in the image). Without a database, the memory backend uses the plain-Python Louvain method.

<!-- graph:begin -->
**In the graph**

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../images/flow/flow-communities-dark.png">
    <img src="../images/flow/flow-communities-light.png" alt="Neo4j Browser graph. Purple entity nodes point with IN_COMMUNITY to a red community node." width="700">
  </picture>
</p>

Each community node with the entities that belong to it. Query `examples/flow/queries/view-communities.cypher`; counted from it:

<!-- output: view-counts-communities -->
```text
Nodes drawn: 7
  Entity          6
  Community       1
Relationships drawn: 6
  IN_COMMUNITY    6
```
<!-- graph:end -->

**Proof**

- Code: `src/kg_poc/docint/graph/communities/service.py`, `src/kg_poc/docint/graph/communities/detect.py`
- Test: `tests/unit/test_docint_communities.py`

<!-- stage-graph:begin -->
## In the graph

| Step | Picture | Nodes drawn | Relationships drawn |
|---|---|---|---|
| 1. Ontology | `flow-schema` | 9 | 15 |
| 2. Entities and relations | `flow-entity-graph` | 15 | 13 |
| 3. Entity resolution | `flow-resolution` | 13 | 13 |
| 4. Communities and reports | `flow-communities` | 7 | 6 |
<!-- stage-graph:end -->

## Advantages

- Every fact points back to the exact chunk and sentence that supports it.
- A merge never destroys data: it is a link, it has a reason, and `docs graph undo` takes it back.
- Whole-collection questions have reports to read, instead of a guess from a few chunks.

## Limits

- The rule-based extractor is narrow; the checker keeps it honest but cannot make it find more.
- Leiden on a tiny corpus mostly follows the documents.
- References such as `Annex A` or `Policy 4.2` are reported as unresolved when the target is not in the corpus.

## Next steps

[Knowledge stores](06-knowledge-stores.md) shows where all of this lives and how it is searched.
