"""The section figures for the README and the docs. Each builder takes a palette and returns a Canvas.

Rules (same as figures.py): no title, no text on connectors, short labels next to the element, one icon per concept
(see concepts.py), everything on a 4 px grid. `FIGURES` lists every themed figure written by render_diagrams.py.
"""

from __future__ import annotations

from collections.abc import Callable

from .approach import approach
from .canvas import Canvas
from .flow_stage import FLOW_FIGURES, STEP_FIGURES
from .journey import journey
from .keycloak_map import keycloak_map
from .model_figures import (
    answer_statuses,
    graph_model,
    graph_plus_documents,
    neo4j_roles,
    property_graph,
    question_context,
    sample_data,
)
from .one_pdf_stages import ONE_PDF_FIGURES
from .ops_figures import config_precedence, connection_retries, container_limits, health_checks
from .readme_figures import extension_points, production_gap, test_layers, verify_pipeline
from .release_figures import (
    backup_restore,
    cleanup_states,
    gates,
    release_lifecycle,
    release_storage,
    release_story_demo,
    release_story_walkthrough,
    upgrade_path,
)
from .sign_in_steps import SIGN_IN_FIGURES
from .stage_map import stage_map
from .theme import Theme
from .walk_steps import WALK_FIGURES
from .walkthrough_figures import (
    document_trace,
    extraction,
    ingest_flow,
    ingest_pipeline,
    question_flow,
    walkthrough_flow,
)

FIGURES: dict[str, Callable[[Theme], Canvas]] = {
    "stage-map": stage_map,
    "one-pdf-journey": journey,
    "approach": approach,
    "keycloak-map": keycloak_map,
    **FLOW_FIGURES,
    **STEP_FIGURES,
    **WALK_FIGURES,
    **SIGN_IN_FIGURES,
    **ONE_PDF_FIGURES,
    "graph-model": graph_model,
    "answer-statuses": answer_statuses,
    "gates": gates,
    "release-story": release_story_demo,
    "walkthrough-releases": release_story_walkthrough,
    "question-context": question_context,
    "graph-plus-documents": graph_plus_documents,
    "sample-data": sample_data,
    "extraction": extraction,
    "walkthrough-flow": walkthrough_flow,
    "document-trace": document_trace,
    "verify-pipeline": verify_pipeline,
    "test-layers": test_layers,
    "extension-points": extension_points,
    "production-gap": production_gap,
    "config-precedence": config_precedence,
    "health-checks": health_checks,
    "container-limits": container_limits,
    "ingest-pipeline": ingest_pipeline,
    "ingest-flow": ingest_flow,
    "question-flow": question_flow,
    "property-graph": property_graph,
    "neo4j-roles": neo4j_roles,
    "release-storage": release_storage,
    "release-lifecycle": release_lifecycle,
    "cleanup-states": cleanup_states,
    "connection-retries": connection_retries,
    "backup-restore": backup_restore,
    "upgrade-path": upgrade_path,
}
