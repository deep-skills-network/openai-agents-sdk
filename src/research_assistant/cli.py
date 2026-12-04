"""Command line interface.

uv run research-assistant ask "Compare agent frameworks for enterprise use" --workflow evaluator
uv run research-assistant workflows
uv run research-assistant serve
"""

from __future__ import annotations

import argparse
import asyncio
import sys

from research_assistant.config import get_settings
from research_assistant.schemas import ResearchRequest
from research_assistant.service import ResearchService
from research_assistant.workflows import WORKFLOWS


async def _ask(query: str, workflow: str, faults: str | None, show_metrics: bool) -> int:
    service = ResearchService(get_settings(), faults=faults)
    async for event in service.stream(ResearchRequest(query=query, workflow=workflow)):
        if event.type in ("status", "warning"):
            prefix = "!" if event.type == "warning" else "·"
            print(f"{prefix} {event.message}", file=sys.stderr)
        elif event.outcome is not None:
            outcome = event.outcome
            print(outcome.markdown)
            if show_metrics:
                print(outcome.metrics.model_dump_json(indent=2), file=sys.stderr)
            detail = f": {outcome.message}" if outcome.message else ""
            print(f"= status: {outcome.status}{detail}", file=sys.stderr)
            return 0 if outcome.status in ("succeeded", "degraded") else 1
    return 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="research-assistant")
    sub = parser.add_subparsers(dest="command", required=True)

    ask = sub.add_parser("ask", help="Run one research request")
    ask.add_argument("query")
    ask.add_argument("--workflow", default="chain", choices=sorted(WORKFLOWS))
    ask.add_argument(
        "--faults", default=None, help="Inject faults, e.g. 'papers:timeout,web:inject'"
    )
    ask.add_argument("--metrics", action="store_true", help="Print run metrics to stderr")

    sub.add_parser("workflows", help="List workflow patterns")

    serve = sub.add_parser("serve", help="Run the API + web UI locally")
    serve.add_argument("--port", type=int, default=8000)

    args = parser.parse_args(argv)
    if args.command == "ask":
        return asyncio.run(_ask(args.query, args.workflow, args.faults, args.metrics))
    if args.command == "workflows":
        for w in WORKFLOWS.values():
            print(f"{w.name:<13} {w.pattern:<30} {w.description}")
        return 0
    if args.command == "serve":
        import uvicorn

        uvicorn.run("research_assistant.api:app", host="127.0.0.1", port=args.port, reload=False)
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
