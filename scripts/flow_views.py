"""Which Neo4j Browser view each step of the document flow shows, or why it shows none.

A step guide has an "In the graph" section. A step that writes to or reads from the graph shows a picture of it, the
Cypher query that draws it and a count of what is drawn. A step that never touches the graph says so in one line instead
of showing a made-up picture. `flow_steps.py` writes these sections from this table and from the saved outputs of
`scripts/capture_flow.sh`, and a test checks that every step has one or the other.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class View:
    """One picture of the live graph: the screenshot's name, the query that draws it and what it shows."""

    name: str  # screenshots are docs/images/flow/<name>-light.png and <name>-dark.png
    query: str  # examples/flow/queries/<query>.cypher
    shows: str  # one sentence
    alt: str  # what the picture looks like, for a reader who cannot see it

    @property
    def counts(self) -> str:
        """The name of the captured output that counts what the picture draws."""
        return f"view-counts-{self.query.removeprefix('view-')}"


@dataclass(frozen=True, slots=True)
class StageFacts:
    """What goes into a stage and what comes out, and the command that does it."""

    inputs: str
    outputs: str
    command: str


V_LEXICAL = View(
    "flow-lexical-graph",
    "view-lexical",
    "The unified document model as stored: each document, its sections, and the chunks, tables and figures on them.",
    "Neo4j Browser graph. Two blue document nodes, each joined to grey section nodes, which are joined to yellow chunk "
    "nodes, green table nodes and pink figure nodes.",
)
V_CHUNKS = View(
    "flow-chunks",
    "view-chunks",
    "The chunks of each document hang from the section they came from, in reading order.",
    "Neo4j Browser graph. Two blue document nodes, each joined to grey section nodes, which are joined to numbered "
    "yellow chunk nodes.",
)
V_SCHEMA = View(
    "flow-schema",
    "view-schema",
    "The ontology as the database holds it: one node for each label and one arrow for each relationship type.",
    "Neo4j Browser schema graph with one node for each label: Document, Section, Chunk, Table, Figure, Mention, "
    "Entity, Community and GraphRun, joined by arrows named after the relationship types.",
)
V_ENTITIES = View(
    "flow-entity-graph",
    "view-entity-graph",
    "The facts between entities: who is party to what, what supplies what, what carries which clause or obligation.",
    "Neo4j Browser graph of purple entity nodes joined by arrows named after the relation, such as PARTY_TO, "
    "SUPPLIES and HAS_OBLIGATION.",
)
V_RESOLUTION = View(
    "flow-resolution",
    "view-resolution",
    "The mentions in both documents merged into one organization, with the SAME_AS link between its two names.",
    "Neo4j Browser graph. Grey mention nodes in two documents point with RESOLVES_TO to two purple entity nodes for "
    "ABC Ltd and ABC Limited, which are joined by SAME_AS.",
)
V_COMMUNITIES = View(
    "flow-communities",
    "view-communities",
    "Each community node with the entities that belong to it.",
    "Neo4j Browser graph. Purple entity nodes point with IN_COMMUNITY to a red community node.",
)
V_KNOWLEDGE = View(
    "flow-knowledge-graph",
    "view-knowledge-graph",
    "The whole stored graph at once: documents, sections, chunks, mentions, entities, facts and the community.",
    "Neo4j Browser graph of everything stored. Blue document nodes, grey sections, yellow chunks, small grey "
    "mentions, purple entities and a red community node, joined by their relationships.",
)
V_VECTOR = View(
    "flow-vector",
    "view-vector",
    "The four chunks the vector index finds nearest to one chunk, each on the section and document it belongs to.",
    "Neo4j Browser graph. Four yellow chunk nodes hang from grey section nodes and blue document nodes.",
)
V_PROVENANCE = View(
    "flow-provenance",
    "view-provenance",
    "The trail from one chunk back to its section and the exact document version that holds it.",
    "Neo4j Browser graph. One yellow chunk node joined to its grey section node and its blue document node.",
)
V_KEYWORD = View(
    "flow-keyword",
    "view-keyword",
    "The chunks the keyword index ranks highest for notice (at most three), with their sections and documents.",
    "Neo4j Browser graph. Yellow chunk nodes hang from grey section nodes and blue document nodes.",
)
V_HYBRID = View(
    "flow-hybrid",
    "view-hybrid",
    "The best keyword hits with the five chunks nearest to the top one by vector, each on its section and document.",
    "Neo4j Browser graph. Yellow chunk nodes found by the keyword index and by the vector index, each on its grey "
    "section node and blue document node.",
)
V_CITATION = View(
    "flow-citation",
    "view-citation",
    "The place an answer cites: the document version, the section Spend by vendor, and the chunk and table in it.",
    "Neo4j Browser graph. A blue document node leads to the grey section node Spend by vendor, which leads to a "
    "yellow chunk node and a green table node.",
)
V_MONITORING = View(
    "flow-monitoring",
    "view-monitoring",
    "The records that monitoring and re-ingest read: one document node for each version loaded, and the build runs.",
    "Neo4j Browser graph. Blue document nodes, one for each loaded document version, and light blue graph run nodes.",
)

# (stage folder, step slug) -> the view that step shows
VIEWS: dict[tuple[str, str], View] = {
    ("04-understanding", "unified-doc-model"): V_LEXICAL,
    ("04-understanding", "chunking"): V_CHUNKS,
    ("05-graph-building", "ontology"): V_SCHEMA,
    ("05-graph-building", "entities-and-relations"): V_ENTITIES,
    ("05-graph-building", "entity-resolution"): V_RESOLUTION,
    ("05-graph-building", "communities-and-reports"): V_COMMUNITIES,
    ("06-knowledge-stores", "knowledge-graph"): V_KNOWLEDGE,
    ("06-knowledge-stores", "vector-index"): V_VECTOR,
    ("06-knowledge-stores", "provenance-and-versions"): V_PROVENANCE,
    ("06-knowledge-stores", "keyword-index"): V_KEYWORD,
    ("07-use-and-operate", "hybrid-retrieval"): V_HYBRID,
    ("07-use-and-operate", "llm-answers-with-citations"): V_CITATION,
    ("07-use-and-operate", "monitoring-and-reingest"): V_MONITORING,
}

_FILE = "The step reads one file and holds its result in memory; nothing is written to Neo4j."
_BEFORE_LOAD = (
    "The step runs before anything is written to Neo4j, on the content in memory, so there is no graph to draw."
)

# (stage folder, step slug) -> one line saying why there is no picture
NOT_IN_THE_GRAPH: dict[tuple[str, str], str] = {
    ("01-business-sources", "ppt"): _FILE,
    ("01-business-sources", "pdf"): _FILE,
    ("01-business-sources", "docx-doc"): _FILE,
    ("01-business-sources", "excel"): _FILE,
    ("01-business-sources", "text"): _FILE,
    ("01-business-sources", "csv-json-xml"): _FILE,
    ("01-business-sources", "html-md"): _FILE,
    ("02-intake", "detect-type"): "The step checks the bytes of a file before it is read; nothing is written to Neo4j.",
    ("02-intake", "malware-scan"): "The step scans the bytes of a file before it is read; nothing is written to Neo4j.",
    ("02-intake", "capture-acl"): (
        "The access rules are only captured here; they are stored later as a property of the Document node, which "
        "the view of the unified document model shows."
    ),
    ("03-content-extraction", "text-and-layout"): _BEFORE_LOAD,
    ("03-content-extraction", "equations"): _BEFORE_LOAD,
    ("03-content-extraction", "forms"): _BEFORE_LOAD,
    ("03-content-extraction", "images"): _BEFORE_LOAD,
    ("03-content-extraction", "charts"): _BEFORE_LOAD,
    ("03-content-extraction", "ocr"): _BEFORE_LOAD,
    ("03-content-extraction", "tables"): _BEFORE_LOAD,
    ("04-understanding", "vision-model"): (
        "The vision model reads a picture and returns text in memory; the text is stored later in a Figure node, "
        "which the view of the unified document model shows."
    ),
    ("04-understanding", "pii-redaction"): (
        "The masking changes the text of a chunk before it is written, so the graph never holds the original; it "
        "adds no node or relationship of its own."
    ),
    ("07-use-and-operate", "business-users"): (
        "Users and their roles are kept in a store outside the graph, and an answer is only read from it; nothing "
        "about users is written to Neo4j."
    ),
}

STAGE_FACTS: dict[str, StageFacts] = {
    "01-business-sources": StageFacts(
        "The PPT, PDF, DOCX and DOC, Excel, text, CSV, JSON, XML, HTML and Markdown files of a folder.",
        "Files with a format and a reader chosen, ready for intake.",
        "`./run.sh docs ingest <folder>`",
    ),
    "02-intake": StageFacts(
        "The files of the folder.",
        "An accepted file with its hash, true type and access rules, or a review item with a reason.",
        "`./run.sh docs ingest <folder>`",
    ),
    "03-content-extraction": StageFacts(
        "The accepted files.",
        "Typed blocks (text, tables, figures, equations, forms and OCR text), each with a page and a box.",
        "`./run.sh docs ingest <folder>`",
    ),
    "04-understanding": StageFacts(
        "The typed blocks.",
        "One document model and masked chunks, written to Neo4j with their where-am-I lines.",
        "`./run.sh docs ingest <folder>`",
    ),
    "05-graph-building": StageFacts(
        "The chunks in Neo4j.",
        "Entities and relations with their evidence, merges that can be undone, and communities.",
        "`./run.sh docs graph build`",
    ),
    "06-knowledge-stores": StageFacts(
        "The chunks and the entity graph.",
        "The stored graph, a vector index, a keyword index and the provenance of every chunk.",
        "`./run.sh docs index`",
    ),
    "07-use-and-operate": StageFacts(
        "A question, or a file that changed.",
        "A checked answer with its citations, or only what changed rebuilt.",
        '`./run.sh docs ask "<question>"`',
    ),
}

# stage folder -> the view that stands for the stage in the README (None: the stage never touches the graph)
STAGE_VIEW: dict[str, View | None] = {
    "01-business-sources": None,
    "02-intake": None,
    "03-content-extraction": None,
    "04-understanding": V_LEXICAL,
    "05-graph-building": V_ENTITIES,
    "06-knowledge-stores": V_KNOWLEDGE,
    "07-use-and-operate": V_CITATION,
}
STAGE_NOT_IN_THE_GRAPH = {
    "01-business-sources": "Stage 1 only reads files, so it has no picture of the graph.",
    "02-intake": "Stage 2 checks the file before it is read, so it has no picture of the graph.",
    "03-content-extraction": "Stage 3 works in memory before the write, so it has no picture of the graph.",
}
