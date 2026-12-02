"""Choose between the local models and their offline fallbacks.

The fallbacks (hashing embeddings, word-overlap re-ranking, pattern-only masking) need nothing installed and always
work. The local models (a sentence-transformers embedder, a cross-encoder re-ranker, spaCy name detection) understand
meaning and names. ``KG_MODELS`` picks: ``offline`` always the fallbacks, ``local`` the models or an error that says
what to run, ``auto`` the models when they are installed and downloaded, otherwise the fallbacks with one warning.
Nothing is ever downloaded here: ``./run.sh models`` does that, on purpose.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

from kg_poc.adapters.docint.cross_encoder_reranker import CrossEncoderReranker
from kg_poc.adapters.docint.local_models import EMBEDDING, RERANKER, SPACY_PIPELINE, LocalModels
from kg_poc.adapters.docint.ollama_embedder import OllamaChunkEmbedder
from kg_poc.adapters.docint.sentence_embedder import SentenceTransformerEmbedder
from kg_poc.adapters.docint.spacy_names import SpacyNameDetector
from kg_poc.config import ConfigError, Settings
from kg_poc.docint.privacy.redaction import PiiDetector
from kg_poc.docint.search.embedding import HashingChunkEmbedder
from kg_poc.docint.search.ports import ChunkEmbedder, Reranker
from kg_poc.docint.search.rerank import OverlapReranker

log = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class ModelKit:
    """The three model-backed parts, either local or offline, handed to the services that use them."""

    embedder: ChunkEmbedder
    reranker: Reranker
    name_detectors: tuple[PiiDetector, ...]
    local: bool
    fallbacks: tuple[ChunkEmbedder, ...] = ()  # embedders an older index may have been built with (offline)


def offline_kit(settings: Settings) -> ModelKit:
    """The fallbacks: an Ollama embedding model when one is named, else hashing; word-overlap re-ranking; no names."""
    return ModelKit(_fallback_embedder(settings), OverlapReranker(), (), local=False)


def model_kit_for(settings: Settings, locator: LocalModels | None = None) -> ModelKit:
    """Pick the local models or the fallbacks as KG_MODELS says."""
    if settings.models == "offline":
        return offline_kit(settings)
    found = locator or LocalModels(settings.models_dir)
    missing = found.missing()
    if missing:
        if settings.models == "local":
            raise ConfigError(
                "KG_MODELS=local but the local models are not ready:\n  - "
                + "\n  - ".join(missing)
                + "\nRun ./run.sh models to install and download them, or set KG_MODELS=offline."
            )
        log.warning(
            "local models not ready (%s); using the offline fallbacks. Run ./run.sh models.", "; ".join(missing)
        )
        return offline_kit(settings)
    embedder: ChunkEmbedder = (
        OllamaChunkEmbedder(settings.ollama_url, settings.embed_model)
        if settings.embed_model
        else SentenceTransformerEmbedder.from_folder(
            found.folder(EMBEDDING), f"sentence-transformers:{EMBEDDING.label}"
        )
    )
    return ModelKit(
        embedder,
        CrossEncoderReranker.from_folder(found.folder(RERANKER), f"cross-encoder:{RERANKER.label}"),
        (SpacyNameDetector.from_package(SPACY_PIPELINE),),
        local=True,
        fallbacks=(_fallback_embedder(settings),),
    )


def _fallback_embedder(settings: Settings) -> ChunkEmbedder:
    """An Ollama embedding model when KG_EMBED_MODEL is set, else the hashing embedder."""
    if settings.embed_model:
        return OllamaChunkEmbedder(settings.ollama_url, settings.embed_model)
    return HashingChunkEmbedder()
