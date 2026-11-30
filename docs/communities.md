# Communities: the big picture across a whole collection

A question such as "give me the big picture across all contracts" has no single passage that answers it. The answer is spread over the whole graph, so the system builds a short report per group of linked entities ahead of time and answers from those reports.

```bash
./run.sh docs ingest
./run.sh docs graph build
./run.sh docs graph communities --full
./run.sh docs ask "Give me the big picture across all contracts"
```

## How they are built

`CommunityService.refresh` reads the entity graph, joins merged entities to their canonical one, and weighs each link between two entities by how many facts connect them. `HAS_CLAUSE` and `HAS_OBLIGATION` count a quarter as much as a link between businesses and products, because a clause hangs off its contract and says little about how businesses relate. `LouvainDetector` groups the entities (it moves one entity at a time to the neighboring group that raises modularity most, then repeats on the groups; the order is fixed so a rebuild on the same graph gives the same groups). Groups of fewer than three entities are left out: two linked entities are a fact, not a community.

`RuleSummarizer` writes each report from what the graph holds: how many entities and documents, the main entities (clauses are left out of the title), the link types with counts, and up to two sentences of evidence taken from the facts. Nothing in a report comes from a model, so it cannot say anything the sources do not.

## Where they live

Each community is a `Community` node with an `IN_COMMUNITY` link from each member entity (`Neo4jCommunityStore`; `InMemoryCommunityStore` for the memory backend). The node holds the title, report, size, source documents and build time. Clearing the entity graph clears its communities with it, so a stale report cannot outlive its graph.

## Keeping them fresh

`docs graph build`, `graph decide` and `graph undo` refresh the communities after they change the graph, and `docs delete` refreshes them after removing a file, so a report never describes facts that were deleted. `docs graph communities --refresh` rebuilds on demand; put it on a nightly schedule to match a corpus that changes outside these commands.

## How a question uses them

The router sends overview questions to the big-picture path. `StoredCommunities` returns the reports that share words with the question, or the largest ones when the question names nothing in particular. The reports go through the same writer, claim checker and answer ladder as every other path, and the answer cites them as community evidence.

## Limits

- The grouping is Louvain. Leiden is a related method that fixes a rare case where Louvain leaves a poorly connected group; it is not in the Community edition and is not implemented here.
- Reports are extractive and short. A model-written report would be another `CommunitySummarizer`; it is not exercised here.
- On this small corpus the groups mostly follow documents. A larger corpus gives groups that cross documents.
- Reports are built over everything; building them per access level would need access control, which is not built here.
