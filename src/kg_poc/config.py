"""Settings from environment variables, with local defaults that match docker-compose.yml.

``Settings.from_env`` validates everything it reads and raises one ``ConfigError`` that lists every problem, so a bad
``.env`` is fixed in one pass. The development password is accepted only for a Neo4j on this machine.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Literal, cast, get_args
from urllib.parse import urlparse

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DEV_PASSWORD = "kgpoc-local-only"  # noqa: S105 - the local container default; refused for any non-local Neo4j
Backend = Literal["neo4j", "memory"]
LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR"]
LogFormat = Literal["text", "json"]
ReadGuardName = Literal["process", "direct"]
OcrEngine = Literal["auto", "tesseract", "apple-vision", "none"]
MalwareScannerName = Literal["auto", "clamav", "signature", "stub"]
PiiMode = Literal["on", "off"]
CommunityMethod = Literal["auto", "leiden", "louvain"]
ModelMode = Literal["auto", "local", "offline"]
AuthMode = Literal["auto", "oidc", "stated"]
MembershipMode = Literal["token", "live"]
VectorQuantization = Literal["binary", "scalar", "none"]
TelemetryMode = Literal["off", "console", "otlp"]

BACKENDS: tuple[str, ...] = get_args(Backend)
NEO4J_SCHEMES = ("bolt", "bolt+s", "bolt+ssc", "neo4j", "neo4j+s", "neo4j+ssc")
ENCRYPTED_SCHEMES = ("bolt+s", "bolt+ssc", "neo4j+s", "neo4j+ssc")
LOG_LEVELS: tuple[str, ...] = get_args(LogLevel)
LOG_FORMATS: tuple[str, ...] = get_args(LogFormat)
READ_GUARDS: tuple[str, ...] = get_args(ReadGuardName)
OCR_ENGINES: tuple[str, ...] = get_args(OcrEngine)
MALWARE_SCANNERS: tuple[str, ...] = get_args(MalwareScannerName)
PII_MODES: tuple[str, ...] = get_args(PiiMode)
COMMUNITY_METHODS: tuple[str, ...] = get_args(CommunityMethod)
MODEL_MODES: tuple[str, ...] = get_args(ModelMode)
AUTH_MODES: tuple[str, ...] = get_args(AuthMode)
MEMBERSHIP_MODES: tuple[str, ...] = get_args(MembershipMode)
VECTOR_QUANTIZATIONS: tuple[str, ...] = get_args(VectorQuantization)
TELEMETRY_MODES: tuple[str, ...] = get_args(TelemetryMode)
MIN_SECRET_LENGTH = 16
LOCAL_HOSTS = frozenset({"localhost", "127.0.0.1", "::1"})
MIN_PASSWORD_LENGTH = 8  # Neo4j refuses shorter passwords


class ConfigError(ValueError):
    """The settings are unusable. The message names every offending variable and what is accepted."""


def is_local_host(uri: str) -> bool:
    """Return whether the database address points at this machine."""
    return (urlparse(uri).hostname or "") in LOCAL_HOSTS


@dataclass(frozen=True, slots=True)
class Settings:
    """All settings, read from environment variables."""

    backend: Backend = "neo4j"
    passage_store: str = "neo4j-fulltext"  # neo4j-fulltext | file-keyword | file-vector | memory-keyword
    neo4j_uri: str = "bolt://localhost:17687"
    neo4j_user: str = "neo4j"
    neo4j_read_only: bool = False  # KG_NEO4J_READ_ONLY=1: every query in read access mode (./run.sh ask and api)
    neo4j_password: str = field(default=DEV_PASSWORD, repr=False)  # never shown when settings are printed or logged
    neo4j_database: str = "neo4j"
    data_dir: Path = PROJECT_ROOT / "data"
    state_dir: Path = PROJECT_ROOT / ".state"
    models_dir: Path = PROJECT_ROOT / ".models"  # downloaded model files; kept when .state/ is reset
    log_level: LogLevel = "WARNING"
    log_format: LogFormat = "text"
    neo4j_connect_timeout: float = 10.0  # seconds to open one connection
    neo4j_connect_retries: int = 3  # attempts at startup before giving up (transient errors only)
    neo4j_retry_seconds: float = 15.0  # how long a transaction is retried after a transient error
    neo4j_ca_file: str = ""  # a CA certificate: Bolt is then encrypted and the server certificate checked against it
    read_guard: ReadGuardName = "process"  # how document readers are run (see KG_READ_GUARD)
    ocr_engine: OcrEngine = "auto"  # text from scans and pictures
    vision_model: str = ""  # an Ollama vision model for charts; empty means off
    page_vlm: str = ""  # an Ollama vision model that reads scanned pages, checked by OCR; empty means OCR alone
    ollama_url: str = "http://localhost:11434"
    ollama_timeout: float = 180.0  # seconds one model call may take
    ollama_retries: int = 2  # tries after the first, for failures that may pass (no connection, timeout, 429, 5xx)
    embed_model: str = ""  # an Ollama embedding model for chunk search; empty means the hashing embedder
    vector_quantization: VectorQuantization = "binary"  # of the Neo4j vector index: binary (rescored), scalar or none
    otel: TelemetryMode = "off"  # OpenTelemetry traces and metrics: off, console (standard error) or otlp
    extract_model: str = ""  # an Ollama model that extracts entities; empty means the rule extractor
    malware_scanner: MalwareScannerName = "auto"  # the scan at the front door
    pii: PiiMode = "on"  # mask personal data before any index sees the text
    communities: CommunityMethod = "auto"  # leiden (Neo4j Graph Data Science) or louvain (plain Python)
    models: ModelMode = "auto"  # local models (embeddings, re-ranker, name detection) or the offline fallbacks
    spend_cap: float | None = None  # US dollars; a run whose estimated cost is higher stops before it starts
    answer_model: str = ""  # an Ollama model that writes answers; empty means the extractive writer
    context_model: str = ""  # an Ollama model that writes a short context for each chunk at ingest; empty means none
    judge_model: str = ""  # an Ollama model that judges faithfulness in ask-eval; empty means the lexical judge
    oidc_issuer: str = "http://127.0.0.1:18080/realms/kgpoc"  # the Keycloak realm that signs access tokens
    oidc_client: str = "kgpoc-cli"  # the public client the command line logs in with
    oidc_audience: str = "kgpoc-api"  # the audience every accepted access token must name
    oidc_ca_file: str = ""  # a PEM bundle that https calls to the issuer trust; empty means the system trust store
    auth_mode: AuthMode = "auto"  # who is asking: auto (--user if given, else the sign-in), oidc (sign-in only), stated
    principal_map: str = ""  # a JSON file mapping source group names to group paths; empty maps a path to itself
    membership: MembershipMode = "token"  # token: groups as the token says; live: read from Keycloak, cached briefly
    membership_ttl: float = 30.0  # seconds a live membership read is reused
    sync_client: str = "kgpoc-sync"  # the service account that reads memberships
    sync_secret: str = field(default="", repr=False)  # its secret; never shown when settings are printed or logged
    api_host: str = "127.0.0.1"  # where `kgpoc serve` listens
    api_port: int = 18000
    api_tls_cert: str = ""  # a server certificate (PEM): `kgpoc serve` then speaks HTTPS; needs KG_API_TLS_KEY
    api_tls_key: str = ""  # its private key (PEM)
    api_rate: int = 60  # requests per minute per signed-in user
    api_timeout: float = 30.0  # seconds one question may take
    api_max_body: int = 16_384  # bytes
    api_concurrency: int = 2  # questions answered at the same time

    @staticmethod
    def from_env(env: Mapping[str, str] | None = None) -> Settings:
        """Read the settings from environment variables, with defaults and checks."""
        e = os.environ if env is None else env
        d = Settings()
        errors: list[str] = []
        backend = e.get("KG_BACKEND", d.backend)
        default_store = "memory-keyword" if backend == "memory" else d.passage_store
        settings = Settings(
            backend=cast("Backend", backend),  # every choice below is checked by problems()
            passage_store=e.get("KG_PASSAGE_STORE", default_store),
            neo4j_uri=e.get("NEO4J_URI", d.neo4j_uri),
            neo4j_user=e.get("NEO4J_USER", d.neo4j_user),
            neo4j_password=e.get("NEO4J_PASSWORD", d.neo4j_password),
            neo4j_database=e.get("NEO4J_DATABASE", d.neo4j_database),
            data_dir=Path(e.get("KG_DATA_DIR", str(d.data_dir))),
            state_dir=Path(e.get("KG_STATE_DIR", str(d.state_dir))),
            models_dir=Path(e.get("KG_MODELS_DIR", str(d.models_dir))),
            log_level=cast("LogLevel", e.get("KG_LOG_LEVEL", d.log_level).upper()),
            log_format=cast("LogFormat", e.get("KG_LOG_FORMAT", d.log_format).lower()),
            read_guard=cast("ReadGuardName", e.get("KG_READ_GUARD", d.read_guard).lower()),
            ocr_engine=cast("OcrEngine", e.get("KG_OCR", d.ocr_engine).lower()),
            vision_model=e.get("KG_VISION_MODEL", d.vision_model),
            page_vlm=e.get("KG_PAGE_VLM", d.page_vlm),
            ollama_url=e.get("KG_OLLAMA_URL", d.ollama_url),
            embed_model=e.get("KG_EMBED_MODEL", d.embed_model),
            vector_quantization=cast(
                "VectorQuantization", e.get("KG_VECTOR_QUANTIZATION", d.vector_quantization).lower()
            ),
            otel=cast("TelemetryMode", e.get("KG_OTEL", d.otel).lower()),
            extract_model=e.get("KG_EXTRACT_MODEL", d.extract_model),
            answer_model=e.get("KG_ANSWER_MODEL", d.answer_model),
            judge_model=e.get("KG_JUDGE_MODEL", d.judge_model),
            context_model=e.get("KG_CONTEXT_MODEL", d.context_model),
            oidc_issuer=e.get("KG_OIDC_ISSUER", d.oidc_issuer).rstrip("/"),
            oidc_client=e.get("KG_OIDC_CLIENT", d.oidc_client),
            oidc_audience=e.get("KG_OIDC_AUDIENCE", d.oidc_audience),
            oidc_ca_file=e.get("KG_OIDC_CA_FILE", d.oidc_ca_file),
            auth_mode=cast("AuthMode", e.get("KG_AUTH", d.auth_mode).lower()),
            principal_map=e.get("KG_PRINCIPAL_MAP", d.principal_map),
            membership=cast("MembershipMode", e.get("KG_MEMBERSHIP", d.membership).lower()),
            membership_ttl=_number(e, "KG_MEMBERSHIP_TTL", d.membership_ttl, float, errors),
            sync_client=e.get("KG_SYNC_CLIENT_ID", d.sync_client),
            sync_secret=e.get("KG_SYNC_CLIENT_SECRET", d.sync_secret),
            api_host=e.get("KG_API_HOST", d.api_host),
            api_port=_number(e, "KG_API_PORT", d.api_port, int, errors),
            api_rate=_number(e, "KG_API_RATE", d.api_rate, int, errors),
            api_timeout=_number(e, "KG_API_TIMEOUT", d.api_timeout, float, errors),
            api_max_body=_number(e, "KG_API_MAX_BODY", d.api_max_body, int, errors),
            api_concurrency=_number(e, "KG_API_CONCURRENCY", d.api_concurrency, int, errors),
            malware_scanner=cast("MalwareScannerName", e.get("KG_MALWARE_SCANNER", d.malware_scanner).lower()),
            pii=cast("PiiMode", e.get("KG_PII", d.pii).lower()),
            communities=cast("CommunityMethod", e.get("KG_COMMUNITIES", d.communities).lower()),
            models=cast("ModelMode", e.get("KG_MODELS", d.models).lower()),
            ollama_timeout=_number(e, "KG_OLLAMA_TIMEOUT", d.ollama_timeout, float, errors),
            ollama_retries=_number(e, "KG_OLLAMA_RETRIES", d.ollama_retries, int, errors),
            neo4j_connect_timeout=_number(e, "NEO4J_CONNECT_TIMEOUT", d.neo4j_connect_timeout, float, errors),
            neo4j_connect_retries=_number(e, "NEO4J_CONNECT_RETRIES", d.neo4j_connect_retries, int, errors),
            neo4j_retry_seconds=_number(e, "NEO4J_RETRY_SECONDS", d.neo4j_retry_seconds, float, errors),
            neo4j_ca_file=e.get("NEO4J_CA_FILE", d.neo4j_ca_file),
            neo4j_read_only=e.get("KG_NEO4J_READ_ONLY", "").strip().lower() in {"1", "true", "yes"},
            api_tls_cert=e.get("KG_API_TLS_CERT", d.api_tls_cert),
            api_tls_key=e.get("KG_API_TLS_KEY", d.api_tls_key),
        )
        settings = replace(settings, spend_cap=_cap(e, errors))
        errors.extend(settings.problems())
        if errors:
            raise ConfigError("invalid settings:\n  - " + "\n  - ".join(errors))
        return settings

    def problems(self) -> list[str]:
        """Every reason these settings are unusable, as readable lines (empty when they are fine)."""
        found: list[str] = []
        found.extend(self._choice_problems())
        if not self.passage_store:
            found.append("KG_PASSAGE_STORE must not be empty (the known names are listed by the composition root)")
        if self.backend == "memory" and self.passage_store == "neo4j-fulltext":
            found.append("KG_PASSAGE_STORE=neo4j-fulltext needs KG_BACKEND=neo4j")
        if self.backend == "neo4j" and self.passage_store.startswith("memory-"):
            found.append(
                f"KG_PASSAGE_STORE={self.passage_store} lives for one process, so a release built in Neo4j would be "
                "unreadable by the next command; use neo4j-fulltext, file-keyword or file-vector, or KG_BACKEND=memory"
            )
        if self.backend == "memory" and self.communities == "leiden":
            found.append("KG_COMMUNITIES=leiden needs KG_BACKEND=neo4j (Leiden runs in Neo4j Graph Data Science)")
        if self.spend_cap is not None and not 0 <= self.spend_cap < float("inf"):
            found.append(f"KG_SPEND_CAP is {self.spend_cap}; use 0 or more US dollars, or leave it empty for no cap")
        if urlparse(self.ollama_url).scheme not in ("http", "https") or not urlparse(self.ollama_url).hostname:
            found.append(f"KG_OLLAMA_URL is '{self.ollama_url}'; use http://host:port")
        found.extend(self._limit_problems())
        found.extend(self._sign_in_problems())
        if self.backend != "memory":
            found.extend(self._neo4j_problems())
        return found

    def _limit_problems(self) -> list[str]:
        """Return the problems with the time limits and retry counts."""
        found: list[str] = []
        if self.ollama_timeout <= 0:
            found.append("KG_OLLAMA_TIMEOUT must be greater than 0 (seconds)")
        if self.ollama_retries < 0:
            found.append("KG_OLLAMA_RETRIES must not be negative")
        if self.neo4j_connect_timeout <= 0:
            found.append("NEO4J_CONNECT_TIMEOUT must be greater than 0 (seconds)")
        if self.neo4j_connect_retries < 1:
            found.append("NEO4J_CONNECT_RETRIES must be at least 1")
        if self.neo4j_retry_seconds < 0:
            found.append("NEO4J_RETRY_SECONDS must not be negative")
        found.extend(self._tls_problems())
        return found

    def _sign_in_problems(self) -> list[str]:
        """Return the problems with the identity provider settings."""
        found: list[str] = []
        issuer = urlparse(self.oidc_issuer)
        local_http = issuer.scheme == "http" and (issuer.hostname or "") in LOCAL_HOSTS
        if not issuer.hostname or not (issuer.scheme == "https" or local_http):
            found.append(f"KG_OIDC_ISSUER is '{self.oidc_issuer}'; use an https address, or http on 127.0.0.1")
        if self.oidc_ca_file and not Path(self.oidc_ca_file).is_file():
            found.append(f"KG_OIDC_CA_FILE {self.oidc_ca_file} is not a file (./run.sh auth init makes one)")
        if not self.oidc_client.strip():
            found.append("KG_OIDC_CLIENT must not be empty")
        if not self.oidc_audience.strip():
            found.append("KG_OIDC_AUDIENCE must not be empty")
        if not 0 <= self.membership_ttl <= 3600:
            found.append("KG_MEMBERSHIP_TTL must be between 0 and 3600 seconds")
        found.extend(self._api_problems())
        if self.membership == "live" and len(self.sync_secret) < MIN_SECRET_LENGTH:
            found.append(
                f"KG_MEMBERSHIP=live needs KG_SYNC_CLIENT_SECRET (at least {MIN_SECRET_LENGTH} characters; "
                "./run.sh auth init writes one to .env)"
            )
        return found

    def _api_problems(self) -> list[str]:
        """Return the problems with the HTTP API settings."""
        found: list[str] = []
        if not 1 <= self.api_port <= 65535:
            found.append("KG_API_PORT must be a port number (1 to 65535)")
        if self.api_rate < 1 or self.api_concurrency < 1 or self.api_max_body < 256 or self.api_timeout <= 0:
            found.append(
                "KG_API_RATE and KG_API_CONCURRENCY must be at least 1, KG_API_MAX_BODY at least 256 bytes, "
                "and KG_API_TIMEOUT greater than 0"
            )
        if self.api_host not in LOCAL_HOSTS and urlparse(self.oidc_issuer).scheme != "https":
            found.append(
                f"KG_API_HOST={self.api_host} listens beyond this machine, which needs an https KG_OIDC_ISSUER "
                "(and TLS in front of the API)"
            )
        return found

    def _choice_problems(self) -> list[str]:
        """Return the problems with settings that must be one of a few values."""
        choices: tuple[tuple[str, str, tuple[str, ...]], ...] = (
            ("KG_BACKEND", self.backend, BACKENDS),
            ("KG_LOG_LEVEL", self.log_level, LOG_LEVELS),
            ("KG_LOG_FORMAT", self.log_format, LOG_FORMATS),
            ("KG_READ_GUARD", self.read_guard, READ_GUARDS),
            ("KG_OCR", self.ocr_engine, OCR_ENGINES),
            ("KG_MALWARE_SCANNER", self.malware_scanner, MALWARE_SCANNERS),
            ("KG_PII", self.pii, PII_MODES),
            ("KG_COMMUNITIES", self.communities, COMMUNITY_METHODS),
            ("KG_MODELS", self.models, MODEL_MODES),
            ("KG_AUTH", self.auth_mode, AUTH_MODES),
            ("KG_MEMBERSHIP", self.membership, MEMBERSHIP_MODES),
            ("KG_VECTOR_QUANTIZATION", self.vector_quantization, VECTOR_QUANTIZATIONS),
            ("KG_OTEL", self.otel, TELEMETRY_MODES),
        )
        return [
            f"{name} is '{value}'; use one of {', '.join(known)}"
            for name, value, known in choices
            if value not in known
        ]

    def _tls_problems(self) -> list[str]:
        """Return the problems with the TLS files: present, and paired with a scheme that can use them."""
        found: list[str] = []
        if self.neo4j_ca_file:
            if not Path(self.neo4j_ca_file).is_file():
                found.append(f"NEO4J_CA_FILE {self.neo4j_ca_file} is not a file (make one with ./run.sh tls-certs)")
            if urlparse(self.neo4j_uri).scheme not in {"bolt", "neo4j"}:
                found.append("NEO4J_CA_FILE needs NEO4J_URI with bolt:// or neo4j://; encryption is then turned on")
        if bool(self.api_tls_cert) != bool(self.api_tls_key):
            found.append("KG_API_TLS_CERT and KG_API_TLS_KEY go together: set both or neither")
        for name, value in (("KG_API_TLS_CERT", self.api_tls_cert), ("KG_API_TLS_KEY", self.api_tls_key)):
            if value and not Path(value).is_file():
                found.append(f"{name} {value} is not a file (make one with ./run.sh tls-certs)")
        return found

    def _neo4j_problems(self) -> list[str]:
        """Return the problems with the database address, user and password."""
        found: list[str] = []
        parsed = urlparse(self.neo4j_uri)
        if parsed.scheme not in NEO4J_SCHEMES or not parsed.hostname:
            found.append(
                f"NEO4J_URI is '{self.neo4j_uri}'; use scheme://host:port with scheme one of {', '.join(NEO4J_SCHEMES)}"
            )
        if not self.neo4j_user:
            found.append("NEO4J_USER must not be empty")
        if not self.neo4j_database:
            found.append("NEO4J_DATABASE must not be empty")
        if len(self.neo4j_password) < MIN_PASSWORD_LENGTH:
            found.append(f"NEO4J_PASSWORD must be at least {MIN_PASSWORD_LENGTH} characters")
        elif self.neo4j_password == DEV_PASSWORD and parsed.hostname and not is_local_host(self.neo4j_uri):
            found.append(
                f"NEO4J_PASSWORD is the development default, which is refused for {parsed.hostname}; "
                "set a real secret in the environment (not in a committed file)"
            )
        return found


def _cap(env: Mapping[str, str], errors: list[str]) -> float | None:
    """Read the spend cap in US dollars; empty means no cap."""
    raw = env.get("KG_SPEND_CAP", "").strip()
    if not raw:
        return None
    try:
        return float(raw)
    except ValueError:
        errors.append(f"KG_SPEND_CAP is '{raw}'; use a number of US dollars, or leave it empty for no cap")
        return None


def _number[T: (int, float)](env: Mapping[str, str], key: str, default: T, kind: type[T], errors: list[str]) -> T:
    """Read a numeric setting, recording an error when it is not valid."""
    raw = env.get(key)
    if raw is None or raw == "":
        return default
    try:
        return kind(raw)
    except ValueError:
        errors.append(f"{key} is '{raw}'; use a number")
        return default
