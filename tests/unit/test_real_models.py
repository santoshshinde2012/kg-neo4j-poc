"""The real local models, once. Run with ``./run.sh models test`` after ``./run.sh models`` (about a minute).

Skipped when the libraries or model files are not there, so a machine without them still passes ``./run.sh unit``.
"""

from __future__ import annotations

import pytest

from kg_poc.adapters.docint.local_models import LocalModels
from kg_poc.composition import build_app
from kg_poc.config import Settings
from kg_poc.docint.corpus import entries_from_folder
from kg_poc.docint.model import Chunk
from kg_poc.docint.privacy.redaction import DEFAULT_PII_DETECTORS, PatternRedactor
from kg_poc.docint.search.model import Hit
from kg_poc.wiring.docint_models import ModelKit, model_kit_for
from tests.helpers import ANALYST, ROOT

pytestmark = pytest.mark.models


@pytest.fixture(scope="module")
def kit() -> ModelKit:
    settings = Settings(models="local")
    missing = LocalModels(settings.models_dir).missing()
    if missing:
        pytest.skip("local models not ready: " + "; ".join(missing))
    return model_kit_for(settings)


def _dot(a: tuple[float, ...], b: tuple[float, ...]) -> float:
    return sum(x * y for x, y in zip(a, b, strict=True))


def test_the_embedder_understands_meaning_not_only_words(kit: ModelKit) -> None:
    embedder = kit.embedder
    assert embedder.dimensions == 384
    question = embedder.embed("How much does the unit cost?")
    related = embedder.embed("The price of the appliance is 49 dollars.")
    unrelated = embedder.embed("The warranty covers manufacturing defects for two years.")
    assert _dot(question, related) > _dot(question, unrelated) + 0.1
    assert abs(_dot(question, question) - 1.0) < 1e-5


def test_the_cross_encoder_puts_the_passage_that_answers_first(kit: ModelKit) -> None:
    def hit(cid: str, text: str) -> Hit:
        return Hit(Chunk(cid, "D@1", "s", text, "", 1, None, 1), 0.0)

    hits = [
        hit("c1", "The warranty covers manufacturing defects for two years."),
        hit("c2", "Either party may end the agreement with 90 days written notice."),
        hit("c3", "Delivery is within 14 days of an order."),
    ]
    ranked = kit.reranker.rerank("How long is the notice period to end the agreement?", hits)
    assert ranked[0].chunk.id == "c2"
    assert [h.score for h in ranked] == sorted((h.score for h in ranked), reverse=True)


def test_name_detection_masks_people_and_leaves_products_and_defined_terms(kit: ModelKit) -> None:
    redactor = PatternRedactor([d() for d in DEFAULT_PII_DETECTORS], kit.name_detectors)
    text = (
        "Contact Maria Gonzalez at maria.g@acme.example. Signed by John Smith, CEO of Globex Corp. "
        'The Omega Bolt is sold by the Supplier ("the Supplier").'
    )
    masked, found = redactor.redact(text)
    assert "Maria" not in masked
    assert "Smith" not in masked
    assert found["name"] == 2
    assert found["email"] == 1
    assert "Globex Corp" in masked
    assert "Omega Bolt" in masked
    assert 'the Supplier ("the Supplier")' in masked


def test_the_whole_pipeline_runs_on_the_real_models() -> None:
    app = build_app(Settings(backend="memory", passage_store="memory-keyword", read_guard="direct", models="local"))
    app.docint.store.write(app.docint.pipeline.build(entries_from_folder(ROOT / "data" / "docint" / "corpus")))
    report = app.docint.search.indexer.index_all()
    assert report.model.startswith("sentence-transformers:")
    assert report.dimensions == 384
    app.docint.graph.service.build()
    answer = app.docint.qa.answerer.ask("What is the notice period for the Globex contract?", requester=ANALYST)
    assert answer.rung.name == "ANSWER"
    assert "days written notice" in answer.text
