"""Argument parsing helpers shared by the command groups: bounded text, release ids, dataset names."""

from __future__ import annotations

import argparse
import re
from collections.abc import Callable
from pathlib import Path

from kg_poc.config import Settings

MAX_QUESTION_CHARS = 500
MAX_CONTEXT_CHARS = 100
_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")
_RELEASE_ID = re.compile(r"^R\d{4,}$")


def text_arg(limit: int, label: str) -> Callable[[str], str]:
    """Return an argparse type that accepts text up to a length limit."""

    def parse(value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise argparse.ArgumentTypeError(f"{label} must not be empty")
        if len(cleaned) > limit:
            raise argparse.ArgumentTypeError(f"{label} is {len(cleaned)} characters; the limit is {limit}")
        if any(ord(c) < 32 or ord(c) == 127 for c in cleaned):
            raise argparse.ArgumentTypeError(f"{label} must not contain control characters")
        return cleaned

    return parse


def release_id_arg(value: str) -> str:
    """Validate a release id given on the command line."""
    if not _RELEASE_ID.match(value):
        raise argparse.ArgumentTypeError(f"'{value}' is not a release id (expected R0001, R0002, ...)")
    return value


def dataset_name_arg(value: str) -> str:
    """Validate a dataset name given on the command line."""
    if not (_NAME.match(value) or Path(value).is_dir()):
        raise argparse.ArgumentTypeError(f"'{value}' is not a dataset name (letters, digits, - _ .) or a folder")
    return value


def dataset_path(settings: Settings, name: str) -> Path:
    """Return the folder of a named dataset."""
    path = Path(name)
    if not path.is_dir():
        path = settings.data_dir / "datasets" / name
    if not (path / "catalog.csv").is_file():
        raise SystemExit(f"error: dataset '{name}' not found (looked for {path}/catalog.csv)")
    return path
