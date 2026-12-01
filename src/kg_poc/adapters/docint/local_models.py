"""The local models, pinned: what they are, where they live and how to download them.

Three small models run on this machine: an embedding model, a cross-encoder that re-ranks, and a spaCy pipeline that
finds person names. Each Hugging Face model is pinned to one commit, so every machine gets the same files. Nothing here
is imported at startup: the heavy libraries load only when a model is used, and nothing is downloaded unless
``./run.sh models`` (or ``python -m kg_poc.adapters.docint.local_models fetch``) is run on purpose.
"""

from __future__ import annotations

import importlib.util
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import TextIO


@dataclass(frozen=True, slots=True)
class HubModel:
    """One model on the Hugging Face hub, pinned to a commit."""

    role: str
    repo: str
    revision: str
    patterns: tuple[str, ...]  # the files to download; the model is the same, the alternatives are skipped
    megabytes: int  # the download size, for the message shown before fetching

    @property
    def label(self) -> str:
        """The repo and the first eight characters of the pinned commit."""
        return f"{self.repo}@{self.revision[:8]}"


_FILES = ("*.json", "*.txt", "model.safetensors", "1_Pooling/*")
EMBEDDING = HubModel(
    "embeddings", "sentence-transformers/all-MiniLM-L6-v2", "1110a243fdf4706b3f48f1d95db1a4f5529b4d41", _FILES, 90
)
RERANKER = HubModel(
    "re-ranking", "cross-encoder/ms-marco-MiniLM-L6-v2", "233902d25c440f23af6f7d6e94d2946bac0bee0a", _FILES, 90
)
SPACY_PIPELINE = "en_core_web_sm"  # installed from a pinned wheel in uv.lock, about 12 MB
HUB_MODELS = (EMBEDDING, RERANKER)

Downloader = Callable[[HubModel, Path], Path]


def _has(module: str) -> bool:
    """Return whether the module can be imported, without importing it."""
    try:
        return importlib.util.find_spec(module) is not None
    except (ImportError, ValueError):
        return False


def hub_download(model: HubModel, directory: Path) -> Path:
    """Download the pinned files of the model into the folder and return the model's own folder."""
    from huggingface_hub import snapshot_download  # noqa: PLC0415 - heavy; only when a model is downloaded

    return Path(
        snapshot_download(model.repo, revision=model.revision, allow_patterns=list(model.patterns), cache_dir=directory)
    )


class LocalModels:
    """Knows whether the local models can be used here, and where their files are."""

    def __init__(
        self, directory: Path, *, has: Callable[[str], bool] = _has, download: Downloader = hub_download
    ) -> None:
        """Create the model locator."""
        self._directory = directory
        self._has = has
        self._download = download

    def folder(self, model: HubModel) -> Path:
        """Return the folder a downloaded model is in (the hub cache layout), whether or not it is there yet."""
        return self._directory / f"models--{model.repo.replace('/', '--')}" / "snapshots" / model.revision

    def downloaded(self, model: HubModel) -> bool:
        """Return whether the pinned files of the model are on disk."""
        return (self.folder(model) / "model.safetensors").is_file() and (self.folder(model) / "config.json").is_file()

    def download(self, model: HubModel) -> Path:
        """Download the pinned files of the model (a no-op when they are already here) and return the folder."""
        self._download(model, self._directory)
        return self.folder(model)

    def missing(self) -> list[str]:
        """Return one line for everything the local models still need; empty when all of it is in place."""
        lines: list[str] = []
        if not (self._has("sentence_transformers") and self._has("spacy")):
            lines.append("the libraries are not installed (sentence-transformers, spaCy)")
        elif not self._has(SPACY_PIPELINE):
            lines.append(f"the spaCy pipeline {SPACY_PIPELINE} is not installed")
        lines.extend(f"the {m.role} model {m.label} is not downloaded" for m in HUB_MODELS if not self.downloaded(m))
        return lines

    def ready(self) -> bool:
        """Return whether every local model can be loaded without a network."""
        return not self.missing()


def main(
    argv: list[str],
    directory: Path,
    out: TextIO | None = None,
    err: TextIO | None = None,
    models: LocalModels | None = None,
) -> int:
    """Print the status of the local models (``status``) or download them (``fetch``)."""
    out = out or sys.stdout
    err = err or sys.stderr
    action = argv[0] if argv else "status"
    models = models or LocalModels(directory)
    if action == "fetch":
        total = sum(m.megabytes for m in HUB_MODELS)
        out.write(f"Downloading about {total} MB into {directory} (pinned commits, nothing else is fetched):\n")
        for model in HUB_MODELS:
            out.write(f"  {model.role}: {model.label}\n")
            models.download(model)
        action = "status"
    if action != "status":
        err.write(f"unknown action '{action}'; use status or fetch\n")
        return 2
    problems = models.missing()
    if problems:
        out.write("Local models: not ready\n")
        out.writelines(f"  - {line}\n" for line in problems)
        out.write("Run ./run.sh models to install and download them. Until then the offline fallbacks are used.\n")
        return 1
    out.write("Local models: ready\n")
    out.writelines(f"  {m.role}: {m.label}\n" for m in HUB_MODELS)
    out.write(f"  names: spaCy {SPACY_PIPELINE}\n")
    return 0


if __name__ == "__main__":
    from kg_poc.config import Settings

    raise SystemExit(main(sys.argv[1:], Settings.from_env().models_dir))
