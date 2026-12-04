"""Helpers for notebooks and experiments.

from research_assistant.playground import sandbox
async with sandbox() as ctx:
    result = await ctx.run_agent(team.planner(ctx.models), '{"query": "..."}')
"""

from __future__ import annotations

import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from agents import Span, Trace, TracingProcessor, set_trace_processors, set_tracing_disabled

from research_assistant.config import Settings
from research_assistant.context import ResearchContext
from research_assistant.service import ResearchService
from research_assistant.tools.http import make_client


def use_repo_root() -> Path:
    """Make repo-level packages (e.g. `evals`) importable from a notebook's folder."""
    for parent in [Path.cwd(), *Path.cwd().parents]:
        if (parent / "pyproject.toml").exists() and (parent / "evals").is_dir():
            if str(parent) not in sys.path:
                sys.path.insert(0, str(parent))
            return parent
    raise RuntimeError("Run the notebook from inside the openai-agents-sdk repository.")


@asynccontextmanager
async def sandbox(
    settings: Settings | None = None, *, faults: str | None = None
) -> AsyncIterator[ResearchContext]:
    """A fully wired ResearchContext (models, providers, budget) without the service loop."""
    settings = settings or Settings()
    service = ResearchService(settings, faults=faults, persist=False)
    async with make_client(
        timeout_s=settings.tool_timeout_s, user_agent=settings.http_user_agent
    ) as http:
        yield service._new_context(http, user_id="notebook")


class SpanCollector(TracingProcessor):
    """Collects finished spans in memory so you can inspect a trace offline."""

    def __init__(self) -> None:
        self.spans: list[dict[str, Any]] = []

    def on_trace_start(self, trace: Trace) -> None:
        pass

    def on_trace_end(self, trace: Trace) -> None:
        pass

    def on_span_start(self, span: Span[Any]) -> None:
        pass

    def on_span_end(self, span: Span[Any]) -> None:
        from datetime import datetime

        data = span.span_data
        ms = None
        if span.started_at and span.ended_at:
            delta = datetime.fromisoformat(span.ended_at) - datetime.fromisoformat(span.started_at)
            ms = round(delta.total_seconds() * 1000, 1)
        self.spans.append(
            {
                "type": data.type,
                "name": getattr(data, "name", None),
                "started_at": span.started_at,
                "duration_ms": ms,
                "error": span.error,
            }
        )

    def shutdown(self) -> None:
        pass

    def force_flush(self) -> None:
        pass


def collect_spans() -> SpanCollector:
    """Route all SDK spans to an in-memory collector (replaces other processors)."""
    from research_assistant import observability

    collector = SpanCollector()
    observability._configured = True  # stop later service setup from replacing the collector
    set_tracing_disabled(False)
    set_trace_processors([collector])
    return collector


def lab_mode(live_for: str, estimate: str) -> Settings:
    """Print which mode a lab is running in and what that means. Returns the Settings."""
    from research_assistant.config import ENV_FILE

    settings = Settings()
    provider = settings.model_provider.value
    print(f"Settings from: {ENV_FILE or 'environment variables only (no .env found)'}")
    if provider in ("openai", "ollama"):
        model = settings.openai_model if provider == "openai" else settings.ollama_model
        print(
            f"LIVE mode: model={model}"
            f" search={settings.search_backend.value} · cost cap per run ${settings.max_cost_usd}"
            f" · this lab ≈ {estimate}"
        )
    elif provider == "replay":
        print(
            f"REPLAY mode: answering from cassette {settings.cassette}"
            " (recorded live run, no network)"
        )
    else:
        print("SCRIPTED mode: a deterministic test double is answering, not a model.")
        print(f"  This lab is designed to run live for {live_for} (≈ {estimate}).")
        print("  Outputs below show the mechanics; they are not evidence of model behaviour.")
        print(
            "  To switch: set RA_MODEL_PROVIDER=openai in the .env at the repo root"
            " (docs/getting-started.md), then restart the kernel."
        )
    return settings


def is_live(settings: Settings | None = None) -> bool:
    settings = settings or Settings()
    return settings.model_provider.value in ("openai", "ollama")


def sample_for_mode(
    items: list[Any], live_n: int = 8, settings: Settings | None = None
) -> list[Any]:
    """Use every item offline; a small, fixed sample when each item costs real money."""
    return items[:live_n] if is_live(settings) else items
