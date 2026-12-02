# Neo4j Browser views of the inserted graph

See also: [one PDF into a knowledge graph](one-pdf-journey.md), [the flow guides](flow/README.md), [the glossary](glossary.md) and the [README](../README.md).

Every stage that writes to Neo4j or reads from it shows a picture of the graph as Neo4j Browser draws it, the Cypher query
that makes the picture, and a count of the nodes and relationships it draws. This page is the index of those views and the
steps to open each of them yourself. The workflow has 93 sections (seven README stages, the docs index, seven stage guides,
33 step guides, 13 one-PDF stages, 11 walkthrough steps, nine document walkthrough steps, ten sign-in walkthrough steps,
the release section of the README and the stage checklist). A section that never touches the graph says so. Every picture comes in a light and
a dark version that follow the reader's theme.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/one-pdf/one-pdf-whole-graph-dark.png">
    <img src="images/one-pdf/one-pdf-whole-graph-light.png" alt="Neo4j Browser graph of everything the one PDF put in the database. A blue document node leads to gray section nodes, then to yellow chunk nodes, a green table node and a pink figure node. Chunks lead to small gray mention nodes, which resolve to purple entity nodes such as Orion Ltd, ABC Ltd and Sensor-Y, and two red community nodes gather the entities." width="900">
  </picture>
</p>

## Open a view yourself

1. Start the database with `./run.sh reset` and `./run.sh up`, so that nothing else is in it (the schema view draws every
   label the database holds, not only these), and load the sample: `./run.sh docs ingest examples/one-pdf/input`, then
   `./run.sh docs index` and `./run.sh docs graph build`.
2. Open <http://localhost:17474> and connect to `bolt://localhost:17687` with user `neo4j` and password `kgpoc-local-only`
   (the password is for this local container only).
3. Load the style, so the colors match the pictures: type `:style` in the editor and press run, click the upload icon in
   the top right of the frame, choose `examples/neo4j-browser/documents.grass` (or `documents-schema.grass` for the schema
   view; the release workflow views use `release.grass` and `release-schema.grass`) and click Import in the preview. This sets the color and the size of each label.
4. Paste a query from the table below into the editor and press run (Ctrl+Enter or Cmd+Enter).
5. To show a name on a node, click its label in the overview panel under the graph and choose the caption property from the
   list (`title`, `order` or `name`, see the legend). Neo4j Browser keeps captions in its own settings, so this is a click,
   not part of the style file.
6. For a tree such as the document map, open the layout menu (the button at the top right of the graph) and choose
   Hierarchical layout; for a network, leave the default force layout and wait until it stops moving. Press Zoom to fit.
7. Dark mode: Neo4j Browser follows the system theme, and its settings (the gear icon, Theme) can force light or dark.

The pictures are taken with the same query, the same style and these steps by a script, so they can be retaken at any time:
`scripts/capture_one_pdf.sh` for the one-PDF page, `scripts/capture_flow.sh` for the flow guides and
`scripts/capture_walkthrough.sh` for the release walkthrough. The style comes from one
table, `scripts/browser_style.py`, which also writes the four style files; a test fails if they differ.

## The legend

| Label | Color | Caption | What it is |
|---|---|---|---|
| `Document` | blue | title and version | One version of one file |
| `Section` | gray | title | A heading and what is under it |
| `Chunk` | yellow | order (1, 2, 3 ...) | A piece of text that is searched and cited |
| `Table` | green | its label | The rows of a table, kept as data |
| `Figure` | pink | its label | A picture or a chart |
| `Mention` | light gray | the words in the text | One place an entity is named |
| `Entity` | purple | name | One thing, after merging its names |
| `Community` | red | title | A group of entities that belong together |
| `GraphRun` | pale blue | id | The record of a graph build |

The release workflow (the [walkthrough](walkthrough.md)) has its own graph and its own style,
`examples/neo4j-browser/release.grass` (and `release-schema.grass` for the schema view):

| Label | Color | Caption | What it is |
|---|---|---|---|
| `Appliance` | blue | name | A product, such as the Toaster Oven 100 |
| `Feature` | pink | name | Something an appliance has, such as a timer |
| `Food` | orange | name | A food, such as Bagel |
| `Mode` | purple | name | A cooking mode, such as Toast |
| `Manual` | gray | version id | One version of a manual |
| `UseInstruction` | green | shelf and temperature | One table row: this food, in this mode, on this appliance |
| `Alias` | light gray | key | A lowercase spelling that finds a food, mode or appliance |
| `Passage` | yellow | passage id | A piece of manual text that proves an instruction |
| `Release` | slate | id | One release in the registry |
| `ActivePointer` | red | release id | The pointer to the release that readers use |
| `GraphArtifact`, `PassageArtifact`, `ReleaseEvent` | light gray | release id or action | Bookkeeping of a release |

## Views of the one-PDF journey

| View | Picture | Query | Explained in |
|---|---|---|---|
| Everything inserted: document, sections, chunks, table, figure, mentions, entities, facts, communities | `docs/images/one-pdf/one-pdf-whole-graph-light.png` | `examples/one-pdf/queries/view-whole-graph.cypher` | [Stage 9](one-pdf-journey.md#stage-9-present-and-visualize-the-graph) |
| The chunks that carry a vector | `docs/images/one-pdf/one-pdf-embedded-light.png` | `examples/one-pdf/queries/view-embedded.cypher` | [Stage 5](one-pdf-journey.md#stage-5-embed-and-index) |
| Document, sections, chunks, table and figure | `docs/images/one-pdf/one-pdf-lexical-light.png` | `examples/one-pdf/queries/view-lexical.cypher` | [Stage 4](one-pdf-journey.md#stage-4-chunk-and-write-the-document-graph) |
| Document down to the entities, through section, chunk and mention | `docs/images/one-pdf/one-pdf-entities-in-chunks-light.png` | `examples/one-pdf/queries/view-entities-in-chunks.cypher` | [Stage 6](one-pdf-journey.md#stage-6-extract-entities-and-relations) |
| Entities and the facts between them | `docs/images/one-pdf/one-pdf-entity-network-light.png` | `examples/one-pdf/queries/view-entity-network.cypher` | [Stage 6](one-pdf-journey.md#stage-6-extract-entities-and-relations) |
| Mentions merged into one entity by SAME_AS | `docs/images/one-pdf/one-pdf-same-as-light.png` | `examples/one-pdf/queries/view-same-as.cypher` | [Stage 7](one-pdf-journey.md#stage-7-resolve-entities) |
| Entities and their communities | `docs/images/one-pdf/one-pdf-communities-light.png` | `examples/one-pdf/queries/view-communities.cypher` | [Stage 7](one-pdf-journey.md#stage-7-resolve-entities) |
| The schema, one node for each label | `docs/images/one-pdf/one-pdf-schema-light.png` | `examples/one-pdf/queries/view-schema.cypher` | [Stage 8](one-pdf-journey.md#stage-8-load-and-schema-in-neo4j) |
| Chunks the keyword search ranks highest | `docs/images/one-pdf/one-pdf-keyword-light.png` | `examples/one-pdf/queries/view-keyword.cypher` | [Stage 10](one-pdf-journey.md#stage-10-retrieve) |
| Chunks nearest to one chunk by vector | `docs/images/one-pdf/one-pdf-vector-light.png` | `examples/one-pdf/queries/view-vector.cypher` | [Stage 10](one-pdf-journey.md#stage-10-retrieve) |
| The walk from an entity over SUPPLIES and SAME_AS | `docs/images/one-pdf/one-pdf-expansion-light.png` | `examples/one-pdf/queries/view-expansion.cypher` | [Stage 10](one-pdf-journey.md#stage-10-retrieve) |
| The keyword search as a table of chunks and scores | `docs/images/one-pdf/one-pdf-keyword-table-light.png` | `examples/one-pdf/queries/keyword.cypher` | [Stage 10](one-pdf-journey.md#stage-10-retrieve) |
| The vector search as a table of chunks and distances | `docs/images/one-pdf/one-pdf-vector-table-light.png` | `examples/one-pdf/queries/retrieval-vector.cypher` | [Stage 10](one-pdf-journey.md#stage-10-retrieve) |
| The neighbors of one entity as a table | `docs/images/one-pdf/one-pdf-expansion-table-light.png` | `examples/one-pdf/queries/retrieval-expansion.cypher` | [Stage 10](one-pdf-journey.md#stage-10-retrieve) |
| The citation followed back to the PDF | `docs/images/one-pdf/one-pdf-citation-path-light.png` | `examples/one-pdf/queries/view-citation-path.cypher` | [Stage 11](one-pdf-journey.md#stage-11-answer-with-citations) |
| Both versions after the update | `docs/images/one-pdf/one-pdf-versions-two-light.png` | `examples/one-pdf/queries/view-versions.cypher` | [Stage 13](one-pdf-journey.md#stage-13-re-run-update-and-remove) |
| Version 1 alone after version 2 is deleted | `docs/images/one-pdf/one-pdf-versions-one-light.png` | `examples/one-pdf/queries/view-versions.cypher` | [Stage 13](one-pdf-journey.md#stage-13-re-run-update-and-remove) |

The counts of what each picture draws are printed beside it, in the stage that shows it.

## Views of the release workflow

| View | Picture | Query | Explained in |
|---|---|---|---|
| The release graph R0001 as paths | `docs/images/walkthrough/browser-full-graph-light.png` | `examples/walkthrough/queries/view-full-graph.cypher` | [walkthrough.md](walkthrough.md#62-the-graph-in-neo4j-browser) |
| Everything one hop from the Toaster Oven 100 | `docs/images/walkthrough/browser-appliance-light.png` | `examples/walkthrough/queries/view-appliance.cypher` | [walkthrough.md](walkthrough.md#62-the-graph-in-neo4j-browser) |
| One instruction and the passage that proves it | `docs/images/walkthrough/browser-instruction-evidence-light.png` | `examples/walkthrough/queries/view-instruction-evidence.cypher` | [walkthrough.md](walkthrough.md#62-the-graph-in-neo4j-browser) |
| The same join as a table | `docs/images/walkthrough/browser-evidence-table-light.png` | `examples/walkthrough/queries/view-evidence-table.cypher` | [walkthrough.md](walkthrough.md#62-the-graph-in-neo4j-browser) |
| The schema the release graph uses | `docs/images/walkthrough/browser-schema-light.png` | `examples/walkthrough/queries/view-schema.cypher` | [walkthrough.md](walkthrough.md#62-the-graph-in-neo4j-browser) |
| Full-text search for bagel or toast, as a table | `docs/images/walkthrough/browser-search-light.png` | `examples/walkthrough/queries/view-search.cypher` | [walkthrough.md](walkthrough.md#65-full-text-search) |
| The active release before the switch (R0001) | `docs/images/walkthrough/browser-active-before-light.png` | `examples/walkthrough/queries/view-active.cypher` | [walkthrough.md](walkthrough.md#92-before-and-after-in-the-graph) |
| The active release after the switch (R0003) | `docs/images/walkthrough/browser-active-after-light.png` | `examples/walkthrough/queries/view-active.cypher` | [walkthrough.md](walkthrough.md#92-before-and-after-in-the-graph) |
| All releases side by side | `docs/images/walkthrough/browser-releases-light.png` | `examples/walkthrough/queries/view-releases.cypher` | [walkthrough.md](walkthrough.md#92-before-and-after-in-the-graph) |
| The release registry as a table | `docs/images/walkthrough/browser-registry-light.png` | `examples/walkthrough/queries/view-registry.cypher` | [walkthrough.md](walkthrough.md#9-a-new-manual-version-a-bad-release-then-a-good-one) |
| The appliance sample of the overview | `docs/images/walkthrough/browser-demo-graph-light.png` | `examples/walkthrough/queries/view-demo-graph.cypher` | [overview.md](overview.md) |

After the rollback the active release is R0001 again, so `view-active.cypher` draws the "before" picture; only its
counts are saved ([step 10](walkthrough.md#10-roll-back)).

## Views of the flow guides

| View | Picture | Query | Explained in |
|---|---|---|---|
| Unified document model: documents, sections, chunks, tables, figures | `docs/images/flow/flow-lexical-graph-light.png` | `examples/flow/queries/view-lexical.cypher` | [Unified doc model](flow/04-understanding/02-unified-doc-model.md) |
| Chunks on their sections | `docs/images/flow/flow-chunks-light.png` | `examples/flow/queries/view-chunks.cypher` | [Chunking](flow/04-understanding/03-chunking.md) |
| The ontology as the database holds it | `docs/images/flow/flow-schema-light.png` | `examples/flow/queries/view-schema.cypher` | [Ontology](flow/05-graph-building/01-ontology.md) |
| Facts between entities | `docs/images/flow/flow-entity-graph-light.png` | `examples/flow/queries/view-entity-graph.cypher` | [Entities and relations](flow/05-graph-building/02-entities-and-relations.md) |
| Mentions merged into one organization | `docs/images/flow/flow-resolution-light.png` | `examples/flow/queries/view-resolution.cypher` | [Entity resolution](flow/05-graph-building/03-entity-resolution.md) |
| A community and its entities | `docs/images/flow/flow-communities-light.png` | `examples/flow/queries/view-communities.cypher` | [Communities and reports](flow/05-graph-building/04-communities-and-reports.md) |
| The whole stored graph | `docs/images/flow/flow-knowledge-graph-light.png` | `examples/flow/queries/view-knowledge-graph.cypher` | [Knowledge graph](flow/06-knowledge-stores/01-knowledge-graph.md) |
| Nearest chunks by vector | `docs/images/flow/flow-vector-light.png` | `examples/flow/queries/view-vector.cypher` | [Vector index](flow/06-knowledge-stores/02-vector-index.md) |
| A chunk back to its document version | `docs/images/flow/flow-provenance-light.png` | `examples/flow/queries/view-provenance.cypher` | [Provenance and versions](flow/06-knowledge-stores/03-provenance-and-versions.md) |
| Top chunks by keyword | `docs/images/flow/flow-keyword-light.png` | `examples/flow/queries/view-keyword.cypher` | [Keyword index](flow/06-knowledge-stores/04-keyword-index.md) |
| Keyword hits and their vector neighbors | `docs/images/flow/flow-hybrid-light.png` | `examples/flow/queries/view-hybrid.cypher` | [Hybrid retrieval](flow/07-use-and-operate/01-hybrid-retrieval.md) |
| The path a citation follows | `docs/images/flow/flow-citation-light.png` | `examples/flow/queries/view-citation.cypher` | [Llm answers with citations](flow/07-use-and-operate/02-llm-answers-with-citations.md) |
| Document versions and build runs that monitoring reads | `docs/images/flow/flow-monitoring-light.png` | `examples/flow/queries/view-monitoring.cypher` | [Monitoring and reingest](flow/07-use-and-operate/04-monitoring-and-reingest.md) |

A step that never touches the graph says so in its own "In the graph" section instead of showing a picture.
