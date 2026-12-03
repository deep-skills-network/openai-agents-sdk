"""Logging, tracing and metrics wiring.

- Structured logs (JSON in production) carry `run_id` on every line.
- Agent tracing goes to OpenAI's trace viewer only when the provider is OpenAI
  and tracing is enabled; otherwise the default exporter is replaced, so no
  run ever tries to ship traces with a missing key.
- A local span processor records span durations as log events, giving you
  per-agent/per-tool latency even with no tracing backend.
- With the `otel` extra and `RA_OTEL_ENDPOINT`, spans are also exported as
  OpenTelemetry to any OTLP backend (Jaeger, Phoenix, Grafana Tempo, ...).
"""

from __future__ import annotations

import logging
import sys
from typing import Any

import structlog
from agents import (
    Span,
    Trace,
    TracingProcessor,
    add_trace_processor,
    set_trace_processors,
    set_tracing_disabled,
    set_tracing_export_api_key,
)

from research_assistant.config import ModelProvider, Settings

_configured = False


def configure_logging(settings: Settings) -> None:
    level = getattr(logging, settings.log_level.upper(), logging.INFO)
    logging.basicConfig(stream=sys.stderr, level=level, format="%(message)s")
    renderer: Any = (
        structlog.processors.JSONRenderer()
        if settings.log_json
        else structlog.dev.ConsoleRenderer()
    )
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            renderer,
        ],
        wrapper_class=structlog.make_filtering_bound_logger(level),
        cache_logger_on_first_use=False,
    )


log = structlog.get_logger("research_assistant")


class SpanLogProcessor(TracingProcessor):
    """Logs every finished span with its type, name and duration (ms)."""

    def on_trace_start(self, trace: Trace) -> None:
        pass

    def on_trace_end(self, trace: Trace) -> None:
        pass

    def on_span_start(self, span: Span[Any]) -> None:
        pass

    def on_span_end(self, span: Span[Any]) -> None:
        data = span.span_data
        started, ended = span.started_at, span.ended_at
        duration_ms = None
        if started and ended:
            from datetime import datetime

            duration_ms = round(
                (datetime.fromisoformat(ended) - datetime.fromisoformat(started)).total_seconds()
                * 1000
            )
        log.debug(
            "span",
            span_type=data.type,
            name=getattr(data, "name", None),
            duration_ms=duration_ms,
            error=bool(span.error),
        )

    def shutdown(self) -> None:
        pass

    def force_flush(self) -> None:
        pass


def configure_tracing(settings: Settings) -> None:
    global _configured
    if _configured:
        return
    _configured = True
    processors: list[TracingProcessor] = [SpanLogProcessor()]
    if settings.otel_endpoint:
        from research_assistant.otel import otel_processor  # optional dependency

        processors.append(otel_processor(settings.otel_endpoint))

    send_to_openai = (
        settings.tracing_enabled
        and settings.model_provider is ModelProvider.OPENAI
        and settings.openai_api_key is not None
    )
    if send_to_openai:
        assert settings.openai_api_key is not None
        set_tracing_export_api_key(settings.openai_api_key.get_secret_value())
        for p in processors:
            add_trace_processor(p)  # keep the default OpenAI exporter as well
    elif settings.tracing_enabled:
        set_trace_processors(processors)  # local-only: replace the OpenAI exporter
    else:
        set_tracing_disabled(True)


def configure(settings: Settings) -> None:
    configure_logging(settings)
    configure_tracing(settings)
