"""OpenTelemetry traces and metrics, named after the GenAI semantic conventions.

Two operations are instrumented, both following semantic-conventions-genai v0.1.0 (status: Development):

- retrieval: one ``retrieval`` span (kind INTERNAL) per search, with ``gen_ai.operation.name`` and
  ``gen_ai.retrieval.top_k``, and the ``gen_ai.retrieval.duration`` histogram.
- model calls to Ollama: one CLIENT span named ``{operation} {model}`` with the provider, model and token counts, the
  ``gen_ai.client.inference.duration`` histogram, the ``gen_ai.client.inference.usage.*_tokens`` counters and the
  ``gen_ai.client.inference.operation.*_tokens`` histograms (``gen_ai.client.embeddings.duration`` for embeddings).

Question and document text is never recorded: those attributes are opt-in in the conventions because they are
sensitive. With ``KG_OTEL=off`` (the default) the OpenTelemetry API is a no-op; ``console`` prints spans and metrics to
standard error, so command output stays clean.
"""

from __future__ import annotations

import logging
import sys
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import TYPE_CHECKING

from opentelemetry import metrics, trace
from opentelemetry.trace import SpanKind, Status, StatusCode

if TYPE_CHECKING:
    from opentelemetry.sdk.metrics.export import MetricReader
    from opentelemetry.sdk.trace.export import SpanExporter

log = logging.getLogger(__name__)

SCOPE = "kg_poc"
PROVIDER = "ollama"
DURATION_BUCKETS = (0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0, 30.0, 60.0)
TOKEN_BUCKETS = (1, 4, 16, 64, 256, 1024, 4096, 16384, 65536, 262144, 1048576, 4194304, 16777216, 67108864)
EMBEDDINGS = "embeddings"


@dataclass(slots=True)
class Usage:
    """Token counts a model call reports, filled in by the caller once the reply is back."""

    input_tokens: int | None = None
    output_tokens: int | None = None


class Telemetry:
    """Records retrieval and model-call spans and metrics through the OpenTelemetry API.

    By default it uses the global providers, which are no-ops until :func:`configure` installs the SDK; tests pass
    their own providers.
    """

    def __init__(
        self, tracer_provider: trace.TracerProvider | None = None, meter_provider: metrics.MeterProvider | None = None
    ) -> None:
        """Create the instruments on the given providers, or on the global ones."""
        self._tracer = trace.get_tracer(SCOPE, tracer_provider=tracer_provider)
        meter = metrics.get_meter(SCOPE, meter_provider=meter_provider)
        seconds = list(DURATION_BUCKETS)
        tokens = [float(b) for b in TOKEN_BUCKETS]
        self._retrieval = meter.create_histogram(
            "gen_ai.retrieval.duration",
            "s",
            "Retrieval operation duration.",
            explicit_bucket_boundaries_advisory=seconds,
        )
        self._inference = meter.create_histogram(
            "gen_ai.client.inference.duration",
            "s",
            "GenAI client inference operation duration.",
            explicit_bucket_boundaries_advisory=seconds,
        )
        self._embeddings = meter.create_histogram(
            "gen_ai.client.embeddings.duration",
            "s",
            "GenAI embeddings duration.",
            explicit_bucket_boundaries_advisory=seconds,
        )
        self._used_in = meter.create_counter("gen_ai.client.inference.usage.input_tokens", "{token}")
        self._used_out = meter.create_counter("gen_ai.client.inference.usage.output_tokens", "{token}")
        self._per_in = meter.create_histogram(
            "gen_ai.client.inference.operation.input_tokens", "{token}", explicit_bucket_boundaries_advisory=tokens
        )
        self._per_out = meter.create_histogram(
            "gen_ai.client.inference.operation.output_tokens", "{token}", explicit_bucket_boundaries_advisory=tokens
        )

    @contextmanager
    def retrieval(self, top_k: int, mode: str) -> Iterator[None]:
        """Trace one search and record how long it took. The query text is never recorded."""
        attrs: dict[str, str | int] = {"gen_ai.operation.name": "retrieval"}
        start = time.perf_counter()
        with self._tracer.start_as_current_span("retrieval", kind=SpanKind.INTERNAL) as span:
            span.set_attributes({**attrs, "gen_ai.retrieval.top_k": top_k, "kg_poc.search.mode": mode})
            try:
                yield
            except Exception as exc:
                attrs["error.type"] = type(exc).__name__
                span.set_status(Status(StatusCode.ERROR, type(exc).__name__))
                raise
            finally:
                self._retrieval.record(time.perf_counter() - start, attrs)

    @contextmanager
    def model_call(self, operation: str, model: str) -> Iterator[Usage]:
        """Trace one model call; the caller fills in the token counts from the reply. Prompts are not recorded."""
        attrs: dict[str, str] = {
            "gen_ai.operation.name": operation,
            "gen_ai.provider.name": PROVIDER,
            "gen_ai.request.model": model,
        }
        usage = Usage()
        start = time.perf_counter()
        with self._tracer.start_as_current_span(f"{operation} {model}", kind=SpanKind.CLIENT) as span:
            span.set_attributes(attrs)
            try:
                yield usage
            except Exception as exc:
                attrs["error.type"] = type(exc).__name__
                span.set_status(Status(StatusCode.ERROR, type(exc).__name__))
                raise
            finally:
                elapsed = time.perf_counter() - start
                (self._embeddings if operation == EMBEDDINGS else self._inference).record(elapsed, attrs)
                self._tokens(span, usage, attrs, operation)

    def _tokens(self, span: trace.Span, usage: Usage, attrs: dict[str, str], operation: str) -> None:
        """Put the reported token counts on the span and in the token metrics (inference only)."""
        for key, count, counter, histogram in (
            ("input", usage.input_tokens, self._used_in, self._per_in),
            ("output", usage.output_tokens, self._used_out, self._per_out),
        ):
            if count is None:
                continue
            span.set_attribute(f"gen_ai.usage.{key}_tokens", count)
            if operation != EMBEDDINGS:
                counter.add(count, {**attrs, "gen_ai.token.modality": "text"})
                histogram.record(count, attrs)


_installed = False


def _otlp_span_exporter() -> SpanExporter | None:
    """Return the OTLP/HTTP span exporter (endpoint from the standard OTEL_EXPORTER_OTLP_* settings), or None."""
    try:
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import (  # noqa: PLC0415 - optional group
            OTLPSpanExporter,
        )
    except ImportError:
        log.warning("KG_OTEL=otlp needs the observability group (uv sync --group observability); telemetry stays off")
        return None
    exporter: SpanExporter = OTLPSpanExporter()  # typed here: without the group installed mypy sees Any
    return exporter


def configure(mode: str, service: str = "kg-poc") -> bool:
    """Install the OpenTelemetry SDK once per process for ``console`` or ``otlp``; ``off`` leaves the no-op API.

    ``otlp`` sends traces over OTLP/HTTP, by default to http://localhost:4318 (the Jaeger profile in
    docker-compose.yml listens there); the metrics are then read from the API's /metrics endpoint instead, since a
    trace backend such as Jaeger takes no metrics. Without the exporter package it logs a warning and stays off.
    Returns whether the SDK was installed by this call.
    """
    global _installed  # noqa: PLW0603 - the SDK providers are process-wide by design, installed once
    if mode not in {"console", "otlp"} or _installed:
        return False
    from opentelemetry.sdk.metrics import MeterProvider  # noqa: PLC0415 - only loaded when telemetry is on
    from opentelemetry.sdk.metrics.export import (  # noqa: PLC0415
        ConsoleMetricExporter,
        PeriodicExportingMetricReader,
    )
    from opentelemetry.sdk.resources import Resource  # noqa: PLC0415
    from opentelemetry.sdk.trace import TracerProvider  # noqa: PLC0415
    from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter  # noqa: PLC0415

    spans: SpanExporter | None
    readers: list[MetricReader] = []
    if mode == "otlp":
        spans = _otlp_span_exporter()
        if spans is None:
            return False
    else:
        spans = ConsoleSpanExporter(out=sys.stderr)
        readers.append(PeriodicExportingMetricReader(ConsoleMetricExporter(out=sys.stderr)))
    resource = Resource.create({"service.name": service})
    tracer_provider = TracerProvider(resource=resource)
    tracer_provider.add_span_processor(BatchSpanProcessor(spans))
    trace.set_tracer_provider(tracer_provider)
    metrics.set_meter_provider(MeterProvider(resource=resource, metric_readers=readers))
    _installed = True
    return True
