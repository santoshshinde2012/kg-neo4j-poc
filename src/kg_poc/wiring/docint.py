"""The bundle of document-intelligence services an App carries."""

from __future__ import annotations

from dataclasses import dataclass

from kg_poc.docint.access import AccessGuard
from kg_poc.docint.pipeline import DocIntPipeline
from kg_poc.docint.ports import DocStore
from kg_poc.docint.privacy.redaction import BlockRedactor
from kg_poc.wiring.docint_graph import GraphServices
from kg_poc.wiring.docint_ops import OpsServices
from kg_poc.wiring.docint_qa import QaServices
from kg_poc.wiring.docint_search import SearchServices


@dataclass
class DocIntServices:
    """The document layer: a pipeline that builds a corpus, a store that keeps it, the entity graph, search."""

    store: DocStore
    pipeline: DocIntPipeline
    graph: GraphServices
    search: SearchServices
    qa: QaServices
    redactor: BlockRedactor
    ops: OpsServices
    access: AccessGuard
