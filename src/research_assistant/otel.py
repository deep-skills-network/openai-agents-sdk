# pyright: reportMissingImports=false
"""Optional OpenTelemetry export for Agents SDK spans.

Install with `uv sync --all-groups --extra otel`.

Maps SDK spans to OTel spans with GenAI-flavoured attributes. Kept minimal on
purpose: it shows the mechanism (a TracingProcessor bridging to an open
standard) without hiding it behind a vendor integration.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from agents import Span, Trace, TracingProcessor


def _ns(iso: str | None) -> int | None:
    return int(datetime.fromisoformat(iso).timestamp() * 1e9) if iso else None


class OTelBridge(TracingProcessor):
    def __init__(self, endpoint: str) -> None:
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor

        provider = TracerProvider(resource=Resource.create({"service.name": "research-assistant"}))
        provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=endpoint)))
        self._provider = provider
        self._tracer = provider.get_tracer("research_assistant.agents")

    def on_trace_start(self, trace: Trace) -> None:
        pass

    def on_trace_end(self, trace: Trace) -> None:
        pass

    def on_span_start(self, span: Span[Any]) -> None:
        pass

    def on_span_end(self, span: Span[Any]) -> None:
        data = span.span_data
        name = f"{data.type} {getattr(data, 'name', '') or ''}".strip()
        attributes: dict[str, Any] = {
            "agents.trace_id": span.trace_id,
            "agents.span_type": data.type,
        }
        usage = getattr(data, "usage", None)
        if isinstance(usage, dict):
            attributes["gen_ai.usage.input_tokens"] = usage.get("input_tokens", 0)
            attributes["gen_ai.usage.output_tokens"] = usage.get("output_tokens", 0)
        model = getattr(data, "model", None)
        if model:
            attributes["gen_ai.request.model"] = str(model)
        otel_span = self._tracer.start_span(
            name, start_time=_ns(span.started_at), attributes=attributes
        )
        if span.error:
            from opentelemetry.trace import Status, StatusCode

            otel_span.set_status(Status(StatusCode.ERROR, str(span.error.get("message", ""))))
        otel_span.end(end_time=_ns(span.ended_at))

    def shutdown(self) -> None:
        self._provider.shutdown()

    def force_flush(self) -> None:
        self._provider.force_flush()


def otel_processor(endpoint: str) -> TracingProcessor:
    return OTelBridge(endpoint)
