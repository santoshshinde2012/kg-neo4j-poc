"""OpenTelemetry: retrieval and model-call spans and metrics named after the GenAI conventions, and no text recorded."""

from __future__ import annotations

import json
import sys
import urllib.error
import urllib.request
from collections.abc import Iterator
from typing import Any

import pytest
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import InMemoryMetricReader
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import SpanKind, StatusCode

from kg_poc import telemetry
from kg_poc.adapters.docint import ollama_http
from kg_poc.config import ConfigError, Settings
from kg_poc.docint.memory_store import InMemoryDocStore
from kg_poc.docint.search.memory_index import InMemoryChunkIndex
from kg_poc.docint.search.model import Hit, SearchFilter
from kg_poc.docint.search.service import SearchService
from kg_poc.telemetry import Telemetry
from kg_poc.wiring import docint_search
from kg_poc.wiring.docint_models import offline_kit
from tests.contracts.docstore_contract import sample_build

QUESTION = "Who supplies Sensor-Y to the secret project?"


class Recorder:
    """A Telemetry on in-memory providers, with helpers to read what it recorded."""

    def __init__(self) -> None:
        self.spans = InMemorySpanExporter()
        tracer_provider = TracerProvider()
        tracer_provider.add_span_processor(SimpleSpanProcessor(self.spans))
        self.reader = InMemoryMetricReader()
        self.telemetry = Telemetry(tracer_provider, MeterProvider(metric_readers=[self.reader]))

    def metrics(self) -> dict[str, list[Any]]:
        data = self.reader.get_metrics_data()
        out: dict[str, list[Any]] = {}
        for resource in data.resource_metrics if data else ():
            for scope in resource.scope_metrics:
                for metric in scope.metrics:
                    out[metric.name] = list(metric.data.data_points)
        return out


@pytest.fixture
def recorder() -> Recorder:
    return Recorder()


class _Retriever:
    name = "fake"

    def __init__(self, fail: bool = False) -> None:
        self.fail = fail

    def search(self, query: str, limit: int, flt: SearchFilter) -> list[Hit]:  # noqa: ARG002 - the port's signature
        if self.fail:
            raise RuntimeError("index offline")
        return []


class _Docs:
    def documents(self, as_of: str | None = None) -> list[object]:  # noqa: ARG002 - the port's signature
        return list(sample_build().documents)


def test_a_search_is_one_retrieval_span_with_its_duration(recorder: Recorder) -> None:
    service = SearchService(_Docs(), {"keyword": _Retriever()}, "keyword", recorder.telemetry)  # type: ignore[arg-type]
    service.search(QUESTION, limit=7)
    (span,) = recorder.spans.get_finished_spans()
    assert span.name == "retrieval"
    assert span.kind == SpanKind.INTERNAL
    attributes = dict(span.attributes or {})
    assert attributes == {
        "gen_ai.operation.name": "retrieval",
        "gen_ai.retrieval.top_k": 7,
        "kg_poc.search.mode": "keyword",
    }
    assert QUESTION not in json.dumps(attributes)  # the question is never recorded
    (point,) = recorder.metrics()["gen_ai.retrieval.duration"]
    assert point.count == 1
    assert list(point.explicit_bounds) == list(telemetry.DURATION_BUCKETS)
    assert dict(point.attributes) == {"gen_ai.operation.name": "retrieval"}


def test_a_failed_search_is_marked_with_its_error_type(recorder: Recorder) -> None:
    service = SearchService(_Docs(), {"keyword": _Retriever(fail=True)}, "keyword", recorder.telemetry)  # type: ignore[arg-type]
    with pytest.raises(RuntimeError):
        service.search(QUESTION)
    (span,) = recorder.spans.get_finished_spans()
    assert span.status.status_code == StatusCode.ERROR
    (point,) = recorder.metrics()["gen_ai.retrieval.duration"]
    assert dict(point.attributes)["error.type"] == "RuntimeError"


class _Reply:
    def __init__(self, payload: object) -> None:
        self._payload = json.dumps(payload).encode()

    def __enter__(self) -> _Reply:
        return self

    def __exit__(self, *_: object) -> None:
        return None

    def read(self, *_: object) -> bytes:
        return self._payload


@pytest.fixture
def instrumented(recorder: Recorder, monkeypatch: pytest.MonkeyPatch) -> Iterator[list[object]]:
    replies: list[object] = []

    def urlopen(_request: object, timeout: float) -> _Reply:  # noqa: ARG001 - urlopen's signature
        reply = replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return _Reply(reply)

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(ollama_http, "_sleep", lambda _s: None)
    monkeypatch.setattr(ollama_http, "_policy", ollama_http.CallPolicy(1.0, 0))
    ollama_http.instrument(recorder.telemetry)
    yield replies
    ollama_http.instrument(Telemetry())


def test_a_model_call_records_its_tokens_and_duration(recorder: Recorder, instrumented: list[object]) -> None:
    instrumented.append({"response": "ok", "prompt_eval_count": 120, "eval_count": 30})
    ollama_http.http_post("http://ollama:11434/api/generate", {"model": "qwen3:4b", "prompt": QUESTION})
    (span,) = recorder.spans.get_finished_spans()
    assert span.name == "text_completion qwen3:4b"
    assert span.kind == SpanKind.CLIENT
    attributes = dict(span.attributes or {})
    assert attributes["gen_ai.provider.name"] == "ollama"
    assert attributes["gen_ai.request.model"] == "qwen3:4b"
    assert attributes["gen_ai.usage.input_tokens"] == 120
    assert attributes["gen_ai.usage.output_tokens"] == 30
    assert QUESTION not in json.dumps(attributes)  # prompts are never recorded
    seen = recorder.metrics()
    assert seen["gen_ai.client.inference.usage.input_tokens"][0].value == 120
    assert dict(seen["gen_ai.client.inference.usage.input_tokens"][0].attributes)["gen_ai.token.modality"] == "text"
    assert seen["gen_ai.client.inference.usage.output_tokens"][0].value == 30
    assert seen["gen_ai.client.inference.operation.input_tokens"][0].sum == 120
    assert seen["gen_ai.client.inference.operation.output_tokens"][0].sum == 30
    assert seen["gen_ai.client.inference.duration"][0].count == 1


def test_embeddings_and_failures_are_recorded_their_own_way(recorder: Recorder, instrumented: list[object]) -> None:
    instrumented += [
        {"embedding": [0.1, 0.2]},
        {"embeddings": [[0.1]], "prompt_eval_count": 4},
        urllib.error.URLError("x"),
    ]
    ollama_http.http_post("http://ollama:11434/api/embeddings", {"model": "nomic-embed-text", "prompt": "x"})
    ollama_http.http_post("http://ollama:11434/api/embed", {"model": "nomic-embed-text", "input": "x"})
    with pytest.raises(urllib.error.URLError):
        ollama_http.http_post("http://ollama:11434/api/chat", {"model": "m"})
    names = [s.name for s in recorder.spans.get_finished_spans()]
    assert names == ["embeddings nomic-embed-text", "embeddings nomic-embed-text", "chat m"]
    assert recorder.spans.get_finished_spans()[1].attributes["gen_ai.usage.input_tokens"] == 4  # type: ignore[index]
    seen = recorder.metrics()
    assert seen["gen_ai.client.embeddings.duration"][0].count == 2
    assert "gen_ai.client.inference.usage.input_tokens" not in seen  # embeddings tokens stay off the inference counters
    (failed,) = seen["gen_ai.client.inference.duration"]
    assert dict(failed.attributes)["error.type"] == "URLError"
    assert recorder.spans.get_finished_spans()[2].status.status_code == StatusCode.ERROR


def test_unknown_endpoints_and_odd_counts() -> None:
    assert ollama_http._operation("http://x/api/generate/") == "text_completion"
    assert ollama_http._operation("http://x/other") == "text_completion"
    assert ollama_http._count(True) is None
    assert ollama_http._count("12") is None
    assert ollama_http._count(12) == 12


def test_settings_and_configure(monkeypatch: pytest.MonkeyPatch) -> None:
    assert Settings.from_env({}).otel == "off"
    assert Settings.from_env({"KG_OTEL": "CONSOLE"}).otel == "console"
    with pytest.raises(ConfigError, match="KG_OTEL"):
        Settings.from_env({"KG_OTEL": "jaeger"})
    installed: list[object] = []
    monkeypatch.setattr("opentelemetry.trace.set_tracer_provider", installed.append)
    monkeypatch.setattr("opentelemetry.metrics.set_meter_provider", installed.append)
    monkeypatch.setattr(telemetry, "_installed", False)
    assert telemetry.configure("off") is False
    assert installed == []
    assert telemetry.configure("console") is True
    assert [type(p).__name__ for p in installed] == ["TracerProvider", "MeterProvider"]
    assert telemetry.configure("console") is False  # once per process


def test_otlp_sends_traces_and_leaves_metrics_to_the_endpoint(monkeypatch: pytest.MonkeyPatch) -> None:
    installed: list[object] = []
    monkeypatch.setattr("opentelemetry.trace.set_tracer_provider", installed.append)
    monkeypatch.setattr("opentelemetry.metrics.set_meter_provider", installed.append)
    monkeypatch.setattr(telemetry, "_installed", False)
    exporter = InMemorySpanExporter()
    monkeypatch.setattr(telemetry, "_otlp_span_exporter", lambda: exporter)
    assert telemetry.configure("otlp") is True
    assert len(installed) == 2


def test_otlp_without_the_exporter_stays_off(monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture) -> None:
    monkeypatch.setattr(telemetry, "_installed", False)
    monkeypatch.setitem(sys.modules, "opentelemetry.exporter.otlp.proto.http.trace_exporter", None)
    assert telemetry.configure("otlp") is False
    assert "observability group" in caplog.text
    assert telemetry._installed is False


def test_the_otlp_exporter_is_built_when_installed() -> None:
    pytest.importorskip("opentelemetry.exporter.otlp.proto.http.trace_exporter")
    assert type(telemetry._otlp_span_exporter()).__name__ == "OTLPSpanExporter"


def test_the_wiring_gives_the_search_service_its_telemetry(recorder: Recorder, monkeypatch: pytest.MonkeyPatch) -> None:
    # the search core only knows the RetrievalTracer port; the wiring passes the real Telemetry
    monkeypatch.setattr(docint_search, "Telemetry", lambda: recorder.telemetry)
    docs = InMemoryDocStore()
    docs.write(sample_build())
    services = docint_search.build_search_services(docs, InMemoryChunkIndex(docs), offline_kit(Settings()))
    services.service.search(QUESTION, mode="keyword", limit=2)
    assert [s.name for s in recorder.spans.get_finished_spans()] == ["retrieval"]


def test_a_search_service_with_no_tracer_records_nothing(recorder: Recorder) -> None:
    service = SearchService(_Docs(), {"keyword": _Retriever()}, "keyword")  # type: ignore[arg-type]
    service.search(QUESTION)
    assert recorder.spans.get_finished_spans() == ()
