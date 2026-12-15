"""Command line interface.

uv run research-assistant ask "Compare agent frameworks for enterprise use" --workflow evaluator
uv run research-assistant ask "What should a mentor know about the course?" --role learner
uv run research-assistant workflows
uv run research-assistant serve
uv run research-assistant kb search "release approval checklist" --role analyst
uv run research-assistant kb seed     # writes fixtures/kb to Postgres (needs RA_DATABASE_URL)
uv run research-assistant chats purge # removes deleted chats past retention (needs RA_DATABASE_URL)
"""

from __future__ import annotations

import argparse
import asyncio
import sys

from research_assistant.config import get_settings
from research_assistant.schemas import ResearchRequest
from research_assistant.service import ResearchService
from research_assistant.workflows import WORKFLOWS


async def _ask(
    query: str,
    workflow: str,
    faults: str | None,
    show_metrics: bool,
    role: str | None = None,
    org: str | None = None,
) -> int:
    service = ResearchService(get_settings(), faults=faults)
    principal = None
    if role:  # run as a signed-in role would, to see what it can reach (local demo only)
        if role not in service.policy.roles:
            print(f"Unknown role {role!r}; choose from {service.policy.roles}", file=sys.stderr)
            return 2
        principal = service.policy.principal(f"cli-{role}", role, org_id=org)
        print(
            f"· Running as {role} ({principal.access_level}), tenant {org or 'default'}",
            file=sys.stderr,
        )
    request = ResearchRequest(query=query, workflow=workflow)
    async for event in service.stream(request, principal=principal):
        if event.type in ("status", "warning"):
            prefix = "!" if event.type == "warning" else "·"
            print(f"{prefix} {event.message}", file=sys.stderr)
        elif event.outcome is not None:
            outcome = event.outcome
            print(outcome.markdown)
            kb = [
                f"{e.id} {e.url.removeprefix('kb://')}" for e in outcome.evidence if e.id[0] == "K"
            ]
            if kb:
                print("· Knowledge base evidence: " + ", ".join(kb), file=sys.stderr)
            if show_metrics:
                print(outcome.metrics.model_dump_json(indent=2), file=sys.stderr)
            detail = f": {outcome.message}" if outcome.message else ""
            print(f"= status: {outcome.status}{detail}", file=sys.stderr)
            return 0 if outcome.status in ("succeeded", "degraded") else 1
    return 1


async def _kb(args: argparse.Namespace) -> int:
    from research_assistant.knowledge import (
        PostgresKnowledgeStore,
        build_store,
        load_fixture_documents,
        scope_for,
    )
    from research_assistant.policy import get_policy

    settings = get_settings()
    policy = get_policy(settings.rbac_policy)
    dsn = settings.database_url.get_secret_value() if settings.database_url else None
    store = build_store(dsn, policy)
    if isinstance(store, PostgresKnowledgeStore):
        await store.verify()
    if args.kb_command == "seed":
        if not isinstance(store, PostgresKnowledgeStore):
            print(
                "Set RA_DATABASE_URL first; without it the knowledge base lives in memory "
                "and is seeded at start-up.",
                file=sys.stderr,
            )
            return 1
        count = await store.seed(load_fixture_documents())
        print(f"Wrote {count} chunks from fixtures/kb to Postgres.")
        return 0
    principal = policy.principal("cli", args.role, org_id=args.org)
    scope = scope_for(principal, policy)
    print(f"# {store.backend} store, scope {scope.public(policy.spec.access_levels)}")
    for hit in await store.search(args.query, scope, k=args.k):
        print(f"{hit.score:.3f}  {hit.access_level:<12} {hit.doc_id}  {hit.title}")
    return 0


async def _chats_purge(days: int | None) -> int:
    from research_assistant.chats import PostgresChatStore

    settings = get_settings()
    if settings.database_url is None:
        print(
            "Set RA_DATABASE_URL first; without it chats live in memory and vanish on restart.",
            file=sys.stderr,
        )
        return 1
    store = PostgresChatStore(settings.database_url.get_secret_value())
    await store.verify()
    retention = days if days is not None else settings.chat_retention_days
    count = await store.purge(retention)
    print(f"Purged {count} deleted chats older than {retention} days.")
    return 0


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
    ask.add_argument("--role", default=None, help="Run as this role (rbac.yaml); default: operator")
    ask.add_argument("--org", default=None, help="Clerk organization id (tenant), with --role")

    sub.add_parser("workflows", help="List workflow patterns")

    serve = sub.add_parser("serve", help="Run the API + web UI locally")
    serve.add_argument("--port", type=int, default=8000)

    kb = sub.add_parser("kb", help="Knowledge base: search as a role, or seed Postgres")
    kb_sub = kb.add_subparsers(dest="kb_command", required=True)
    kb_search = kb_sub.add_parser("search", help="Search as a given role")
    kb_search.add_argument("query")
    kb_search.add_argument("--role", default="viewer", help="Role to search as (rbac.yaml)")
    kb_search.add_argument("--org", default=None, help="Clerk organization id (tenant)")
    kb_search.add_argument("-k", type=int, default=5)
    kb_sub.add_parser("seed", help="Write fixtures/kb to Postgres (RA_DATABASE_URL)")

    chats = sub.add_parser("chats", help="Saved chats: purge deleted chats past retention")
    chats_sub = chats.add_subparsers(dest="chats_command", required=True)
    purge = chats_sub.add_parser("purge", help="Remove deleted chats (RA_DATABASE_URL)")
    purge.add_argument(
        "--days", type=int, default=None, help="Retention in days (default RA_CHAT_RETENTION_DAYS)"
    )

    args = parser.parse_args(argv)
    if args.command == "kb":
        return asyncio.run(_kb(args))
    if args.command == "chats":
        if args.days is not None and args.days < 1:
            parser.error("--days must be at least 1")
        return asyncio.run(_chats_purge(args.days))
    if args.command == "ask":
        if args.org and not args.role:
            parser.error("--org needs --role")
        return asyncio.run(
            _ask(args.query, args.workflow, args.faults, args.metrics, args.role, args.org)
        )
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
