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

## The step guides

<!-- steps:begin -->
Each box has its own guide, with a real input, the exact command, the real output and the proof:

| Step | Guide | What it shows |
|---|---|---|
| 1 | [Ontology](05-graph-building/01-ontology.md) | The ontology is the vocabulary: 13 kinds of thing and a short list of relations. |
| 2 | [Entities and relations](05-graph-building/02-entities-and-relations.md) | The extractor finds mentions in each chunk, the checker removes anything the ontology does not allow, and each fact keeps the sentence and chunk that support it. |
| 3 | [Entity resolution](05-graph-building/03-entity-resolution.md) | The same thing written two ways is merged in layers: exact ids, normalized names, then a judge for the rest, with a review queue for pairs it cannot decide. |
| 4 | [Communities and reports](05-graph-building/04-communities-and-reports.md) | Entities that link to each other are grouped (Louvain, in pure Python) and each group gets a short report. |
<!-- steps:end -->

## Step 1: Ontology

The ontology is the vocabulary: 13 kinds of thing and a short list of relations, each with a one-line description. Extraction may use only these, and a checker drops anything else.

**Input**

The chunks from the previous stage (the where-am-I line and text of the PDF's chunks):

<!-- output: s4-chunking-out -->
```text
VENDOR-RISK-REVIEW@1  Vendor Risk Review  (valid 2026-11-01 to now, parser pdf, sha256 d7cff0c0ce44)
  source access rules (stored, not enforced): fs-owner:santosh, fs-mode:-rw-r--r--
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
  source access rules (stored, not enforced): fs-owner:santosh, fs-mode:-rw-r--r--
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
graph run graph-8adcf4896f (extractor rules, cache hits 0)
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

![The lexical graph of the PDF (Document, Section, Chunk, Table, Figure) in Neo4j Browser (Neo4j Browser snapshot)](../images/flow/flow-lexical-graph.png)

> Organizations are found by a legal suffix, by a name in `data/docint/vocabulary.json` (so Globex and Orion are organizations without one), or by a "<Name> supplies <goods>" line. A list is read as Risk entities only inside a risk register. The vocabulary is a hand-kept list: a vendor that is in neither the list nor such a line is missed. A model-based extractor would do better; it is tested with a fake post only.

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

![The mentions in both documents that resolve to the merged organization, in Neo4j Browser (Neo4j Browser snapshot)](../images/flow/flow-resolution.png)

All the facts between entities in Neo4j Browser:

![All the facts between entities in Neo4j Browser (Neo4j Browser snapshot)](../images/flow/flow-entity-graph.png)

**Proof**

- Code: `src/kg_poc/docint/graph/resolution/layers.py`, `src/kg_poc/docint/graph/resolution/names.py`
- Test: `tests/unit/test_docint_graph.py`

## Step 4: Communities and reports

Entities that link to each other are grouped (Louvain, in pure Python) and each group gets a short report. Whole-collection questions are answered from these reports.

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

![The community and its entities in Neo4j Browser (Neo4j Browser snapshot)](../images/flow/flow-communities.png)

> Only one community forms on two documents; on a larger corpus there are more. Louvain stands in for Graph Data Science's Leiden, which is not in Neo4j Community.

**Proof**

- Code: `src/kg_poc/docint/graph/communities/service.py`, `src/kg_poc/docint/graph/communities/detect.py`
- Test: `tests/unit/test_docint_communities.py`

## Advantages

- Every fact points back to the exact chunk and sentence that supports it.
- A merge never destroys data: it is a link, it has a reason, and `docs graph undo` takes it back.
- Whole-collection questions have reports to read, instead of a guess from a few chunks.

## Limits

- The rule-based extractor is narrow; the checker keeps it honest but cannot make it find more.
- Louvain on a tiny corpus mostly follows the documents.
- References such as `Annex A` or `Policy 4.2` are reported as unresolved when the target is not in the corpus.

## Next steps

[Knowledge stores](06-knowledge-stores.md) shows where all of this lives and how it is searched.
