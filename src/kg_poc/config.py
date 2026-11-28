"""Settings from environment variables, with local defaults that match docker-compose.yml."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True, slots=True)
class Settings:
    backend: str = "neo4j"  # neo4j | memory
    passage_store: str = "neo4j-fulltext"  # neo4j-fulltext | file-keyword | file-vector | memory-keyword
    neo4j_uri: str = "bolt://localhost:17687"
    neo4j_user: str = "neo4j"
    neo4j_password: str = "kgpoc-local-only"  # noqa: S105 - local container default; override with NEO4J_PASSWORD
    neo4j_database: str = "neo4j"
    data_dir: Path = PROJECT_ROOT / "data"
    state_dir: Path = PROJECT_ROOT / ".state"

    @staticmethod
    def from_env(env: Mapping[str, str] | None = None) -> Settings:
        e = os.environ if env is None else env
        d = Settings()
        backend = e.get("KG_BACKEND", d.backend)
        default_store = "memory-keyword" if backend == "memory" else d.passage_store
        return Settings(
            backend=backend,
            passage_store=e.get("KG_PASSAGE_STORE", default_store),
            neo4j_uri=e.get("NEO4J_URI", d.neo4j_uri),
            neo4j_user=e.get("NEO4J_USER", d.neo4j_user),
            neo4j_password=e.get("NEO4J_PASSWORD", d.neo4j_password),
            neo4j_database=e.get("NEO4J_DATABASE", d.neo4j_database),
            data_dir=Path(e.get("KG_DATA_DIR", str(d.data_dir))),
            state_dir=Path(e.get("KG_STATE_DIR", str(d.state_dir))),
        )
