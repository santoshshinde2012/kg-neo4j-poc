"""The local models and their offline fallbacks, with fakes: no model is loaded and nothing is downloaded."""

from __future__ import annotations

import io
import logging
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import pytest

from kg_poc.adapters.docint import local_models as lm
from kg_poc.adapters.docint.cross_encoder_reranker import CrossEncoderReranker
from kg_poc.adapters.docint.local_models import EMBEDDING, RERANKER, LocalModels
from kg_poc.adapters.docint.ollama_embedder import OllamaChunkEmbedder
from kg_poc.adapters.docint.sentence_embedder import SentenceTransformerEmbedder
from kg_poc.adapters.docint.spacy_names import SpacyNameDetector
from kg_poc.config import ConfigError, Settings
from kg_poc.docint.model import Block, BlockKind, Chunk
from kg_poc.docint.privacy.redaction import DEFAULT_PII_DETECTORS, PatternRedactor, is_person_column
from kg_poc.docint.search.embedding import HashingChunkEmbedder
from kg_poc.docint.search.model import Hit
from kg_poc.docint.search.rerank import OverlapReranker
from kg_poc.wiring.docint_ingest import redactor_for
from kg_poc.wiring.docint_models import model_kit_for, offline_kit


def _everything_installed(_module: str) -> bool:
    return True


def _nothing_installed(_module: str) -> bool:
    return False


def _fake_download(model: lm.HubModel, directory: Path) -> Path:
    folder = directory / f"models--{model.repo.replace('/', '--')}" / "snapshots" / model.revision
    folder.mkdir(parents=True)
    (folder / "model.safetensors").write_bytes(b"x")
    (folder / "config.json").write_text("{}", encoding="utf-8")
    return folder


def _ready(tmp_path: Path) -> LocalModels:
    models = LocalModels(tmp_path, has=_everything_installed, download=_fake_download)
    for m in lm.HUB_MODELS:
        models.download(m)
    return models


def test_the_models_are_pinned_to_a_commit_and_small() -> None:
    for model in lm.HUB_MODELS:
        assert len(model.revision) == 40
        assert model.megabytes <= 100
        assert model.label.endswith(model.revision[:8])
    assert (EMBEDDING.repo, RERANKER.repo) == (
        "sentence-transformers/all-MiniLM-L6-v2",
        "cross-encoder/ms-marco-MiniLM-L6-v2",
    )


def test_missing_lists_everything_that_is_not_in_place(tmp_path: Path) -> None:
    nothing = LocalModels(tmp_path, has=_nothing_installed).missing()
    assert any("libraries" in line for line in nothing)
    assert sum("not downloaded" in line for line in nothing) == 2
    no_pipeline = LocalModels(tmp_path, has=lambda m: m != lm.SPACY_PIPELINE).missing()
    assert any(lm.SPACY_PIPELINE in line for line in no_pipeline)
    assert _ready(tmp_path / "ok").ready()


def test_a_half_downloaded_model_is_not_ready(tmp_path: Path) -> None:
    models = _ready(tmp_path)
    (models.folder(EMBEDDING) / "model.safetensors").unlink()
    assert models.missing() == [f"the embeddings model {EMBEDDING.label} is not downloaded"]


def test_download_returns_the_folder_of_the_pinned_commit(tmp_path: Path) -> None:
    models = LocalModels(tmp_path, has=_everything_installed, download=_fake_download)
    folder = models.download(RERANKER)
    assert folder == models.folder(RERANKER)
    assert folder.parts[-2:] == ("snapshots", RERANKER.revision)


def test_the_models_command_reports_status_and_fetches(tmp_path: Path) -> None:
    models = LocalModels(tmp_path, has=_everything_installed, download=_fake_download)
    out, err = io.StringIO(), io.StringIO()
    assert lm.main(["status"], tmp_path, out, err, models) == 1
    assert "not ready" in out.getvalue()
    assert "./run.sh models" in out.getvalue()
    out = io.StringIO()
    assert lm.main(["fetch"], tmp_path, out, err, models) == 0
    assert "about 180 MB" in out.getvalue()
    assert "Local models: ready" in out.getvalue()
    assert lm.main([], tmp_path, io.StringIO(), err, models) == 0  # status is the default
    assert lm.main(["nonsense"], tmp_path, io.StringIO(), err, models) == 2
    assert "use status or fetch" in err.getvalue()


def test_the_default_source_of_a_download_is_the_hub(tmp_path: Path) -> None:
    calls: list[tuple[str, str]] = []

    def fake_snapshot(repo: str, **kwargs: object) -> str:
        calls.append((repo, str(kwargs["revision"])))
        return str(tmp_path)

    import sys
    import types

    module = types.ModuleType("huggingface_hub")
    module.snapshot_download = fake_snapshot  # type: ignore[attr-defined]
    sys.modules["huggingface_hub"] = module
    try:
        assert lm.hub_download(EMBEDDING, tmp_path) == tmp_path
    finally:
        del sys.modules["huggingface_hub"]
    assert calls == [(EMBEDDING.repo, EMBEDDING.revision)]


def test_the_default_check_finds_installed_modules_without_importing_them() -> None:
    assert lm._has("json")
    assert not lm._has("no_such_module_anywhere")
    assert not lm._has("")


# ---- choosing between local models and fallbacks -------------------------------------------------------------------


def test_offline_always_uses_the_fallbacks(tmp_path: Path) -> None:
    kit = model_kit_for(Settings(models="offline"), _ready(tmp_path))
    assert not kit.local
    assert isinstance(kit.embedder, HashingChunkEmbedder)
    assert isinstance(kit.reranker, OverlapReranker)
    assert kit.name_detectors == ()


def test_auto_falls_back_with_one_warning_when_the_models_are_not_ready(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.WARNING):
        kit = model_kit_for(Settings(models="auto"), LocalModels(tmp_path, has=_nothing_installed))
    assert not kit.local
    assert [r.getMessage() for r in caplog.records if "local models not ready" in r.getMessage()]
    assert "./run.sh models" in caplog.text


def test_local_stops_with_the_fix_when_the_models_are_not_ready(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match=r"(?s)KG_MODELS=local .*\./run\.sh models.*KG_MODELS=offline"):
        model_kit_for(Settings(models="local"), LocalModels(tmp_path, has=_nothing_installed))


@pytest.mark.parametrize("mode", ["auto", "local"])
def test_ready_models_are_used_and_load_lazily(tmp_path: Path, mode: str) -> None:
    kit = model_kit_for(Settings(models=mode), _ready(tmp_path))  # type: ignore[arg-type]
    assert kit.local
    assert isinstance(kit.embedder, SentenceTransformerEmbedder)
    assert isinstance(kit.reranker, CrossEncoderReranker)
    assert [type(d) for d in kit.name_detectors] == [SpacyNameDetector]
    assert kit.embedder.name == f"sentence-transformers:{EMBEDDING.label}"
    assert kit.reranker.name == f"cross-encoder:{RERANKER.label}"  # naming a model does not load it


def test_an_ollama_embedding_model_still_wins_for_embeddings(tmp_path: Path) -> None:
    kit = model_kit_for(Settings(models="auto", embed_model="nomic"), _ready(tmp_path))
    assert isinstance(kit.embedder, OllamaChunkEmbedder)
    assert isinstance(kit.reranker, CrossEncoderReranker)
    assert offline_kit(Settings(embed_model="nomic")).embedder.name == "ollama:nomic"


def test_the_setting_is_validated(tmp_path: Path) -> None:
    assert Settings(models="sometimes").problems() == ["KG_MODELS is 'sometimes'; use one of auto, local, offline"]  # type: ignore[arg-type]
    assert Settings.from_env({"KG_MODELS": "LOCAL"}).models == "local"
    assert Settings.from_env({"KG_MODELS_DIR": str(tmp_path)}).models_dir == tmp_path
    assert Settings().models == "auto"


# ---- the adapters, with fake models --------------------------------------------------------------------------------


@dataclass
class FakeEncoder:
    loads: int = 0

    def get_embedding_dimension(self) -> int | None:
        return 3

    def encode(self, sentences: str) -> Sequence[float]:
        return [3.0, 4.0, 0.0] if sentences else []


def test_the_embedder_scales_vectors_to_length_one_and_loads_once() -> None:
    loads: list[int] = []

    def load() -> FakeEncoder:
        loads.append(1)
        return FakeEncoder()

    embedder = SentenceTransformerEmbedder(load, "st:fake")
    assert loads == []  # nothing loads until it is used
    assert embedder.embed("price") == (0.6, 0.8, 0.0)
    assert embedder.dimensions == 3
    assert embedder.name == "st:fake"
    embedder.embed("again")
    assert loads == [1]
    with pytest.raises(ValueError, match="returned no vector"):
        embedder.embed("")


def test_the_embedder_measures_the_dimension_when_the_model_does_not_say() -> None:
    class Silent(FakeEncoder):
        def get_embedding_dimension(self) -> int | None:
            return None

    assert SentenceTransformerEmbedder(Silent, "st:silent").dimensions == 3


def _hit(chunk_id: str, text: str, score: float = 0.0) -> Hit:
    return Hit(Chunk(chunk_id, "D@1", "s", text, "", 1, None, 1), score)


class FakeScorer:
    def __init__(self, scores: dict[str, float]) -> None:
        self.scores = scores
        self.pairs: list[tuple[str, str]] = []

    def predict(self, pairs: list[tuple[str, str]]) -> Sequence[float]:
        self.pairs = pairs
        return [self.scores.get(passage.split()[0], 0.0) for _, passage in pairs]


def test_the_reranker_orders_by_the_cross_encoder_score_and_keeps_ties_stable() -> None:
    scorer = FakeScorer({"best": 9.5, "worse": -2.0})
    reranker = CrossEncoderReranker(lambda: scorer, "ce:fake")
    hits = [_hit("c1", "other text"), _hit("c2", "worse text"), _hit("c3", "best text"), _hit("c4", "more text")]
    ranked = reranker.rerank("which?", hits)
    assert [h.chunk.id for h in ranked] == ["c3", "c1", "c4", "c2"]
    assert ranked[0].score == 9.5
    assert all(q == "which?" for q, _ in scorer.pairs)
    assert reranker.name == "ce:fake"
    assert reranker.rerank("anything", []) == []


@dataclass
class FakeEntity:
    label_: str
    start_char: int
    end_char: int
    text: str


@dataclass
class FakeDoc:
    ents: list[FakeEntity]


def _pipeline(text_to_names: dict[str, list[tuple[str, str]]]):  # type: ignore[no-untyped-def]  # noqa: ANN202
    def run(text: str) -> FakeDoc:
        ents = []
        for name, label in text_to_names.get(text, []):
            at = text.index(name)
            ents.append(FakeEntity(label, at, at + len(name), name))
        return FakeDoc(ents)

    return run


def _detector(text: str, *found: tuple[str, str]) -> SpacyNameDetector:
    return SpacyNameDetector(lambda: _pipeline({text: list(found)}))


def test_only_person_entities_that_look_like_names_are_masked() -> None:
    text = "Contact Santosh Shinde at Globex Inc. See Annex B. Ask the Supplier. Code X1 is Acme."
    detector = _detector(
        text,
        ("Santosh Shinde", "PERSON"),
        ("Globex Inc", "PERSON"),  # a company the small model took for a person
        ("Annex B", "PERSON"),  # a document part
        ("Supplier", "PERSON"),  # a defined term, after an article
        ("X1", "PERSON"),  # a code with a digit
        ("Acme", "ORG"),  # not a person at all
    )
    spans = detector.find(text)
    assert [text[s.start : s.end] for s in spans] == ["Santosh Shinde"]
    assert spans[0].replacement == "[name]"
    assert detector.kind == "name"


def test_a_name_is_masked_but_an_email_that_contains_it_is_masked_as_an_email() -> None:
    text = "Write to Santosh Shinde at santosh.shinde@acme.example today."
    redactor = PatternRedactor(
        [d() for d in DEFAULT_PII_DETECTORS],
        [_detector(text, ("Santosh Shinde", "PERSON"), ("santosh.shinde", "PERSON"))],
    )
    masked, found = redactor.redact(text)
    assert masked == "Write to [name] at [email]@acme.example today."
    assert found == {"name": 1, "email": 1}


def test_the_redactor_for_the_settings_adds_the_name_detectors_after_the_patterns() -> None:
    text = "Santosh Shinde"
    names = [_detector(text, ("Santosh Shinde", "PERSON"))]
    assert redactor_for(Settings(pii="on"), names).redact(text)[0] == "[name]"
    assert redactor_for(Settings(pii="on")).redact(text)[0] == text  # without the model there is no name detection
    assert redactor_for(Settings(pii="off"), names).redact(text)[0] == text


def test_names_are_looked_for_in_prose_and_in_person_columns_only() -> None:
    table = "Table with 2 rows. Columns: Product, Contact. Omega Bolt | Santosh Shinde"
    cells = (("Product", "Contact"), ("Omega Bolt", "Santosh Shinde"))
    text_names = {
        table: [("Omega Bolt", "PERSON"), ("Santosh Shinde", "PERSON")],
        "Omega Bolt": [("Omega Bolt", "PERSON")],
        "Santosh Shinde": [("Santosh Shinde", "PERSON")],
        "Ask Santosh Shinde": [("Santosh Shinde", "PERSON")],
    }
    names = SpacyNameDetector(lambda: _pipeline(text_names))
    redactor = PatternRedactor([d() for d in DEFAULT_PII_DETECTORS], [names])
    blocks = [
        Block(BlockKind.TABLE, table, rows=cells),
        Block(BlockKind.PARAGRAPH, "Ask Santosh Shinde"),
        Block(
            BlockKind.FORM_FIELD,
            "Contact: Santosh Shinde",
            rows=(("Contact", "Santosh Shinde"), ("Part", "Omega Bolt")),
        ),
    ]
    out, found = redactor.redact_blocks(blocks)
    assert out[0].rows == (("Product", "Contact"), (("Omega Bolt"), "[name]"))
    assert out[0].text == "Table with 2 rows. Columns: Product, Contact. Omega Bolt | [name]"
    assert out[1].text == "Ask [name]"
    assert out[2].rows == (("Contact", "[name]"), ("Part", "Omega Bolt"))
    assert found["name"] == 3


def test_person_columns_are_recognized_by_their_header() -> None:
    assert all(is_person_column(h) for h in ("Contact", "Owner", "Full name", "Signed by", "Approver", "Employee name"))
    assert not any(is_person_column(h) for h in ("Product", "Name", "Vendor", "Price", "Item name", "Category"))
