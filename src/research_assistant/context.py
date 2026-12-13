"""Per-run context: everything a workflow, tool or guardrail needs, injected.

Passed to `Runner.run(context=...)`, so function tools receive it as
`RunContextWrapper[ResearchContext]`. It is *not* sent to the model: secrets,
budgets and identities live here, outside the model-visible prompt.
"""

from __future__ import annotations

import asyncio
import uuid
from dataclasses import dataclass, field
from typing import Any

import httpx
from agents import Agent, RunConfig, Runner, RunResult, Session
from agents.run_config import ToolExecutionConfig

from research_assistant.budget import RunBudget
from research_assistant.config import Settings
from research_assistant.llm.providers import ModelFactory
from research_assistant.policy import AccessDeniedError, Principal, get_policy, local_principal
from research_assistant.schemas import ProgressEvent, SourceKind, SourceStats
from research_assistant.tools.evidence import EvidenceStore
from research_assistant.tools.sources import SearchProvider


@dataclass
class ResearchContext:
    settings: Settings
    models: ModelFactory
    providers: dict[SourceKind, SearchProvider]
    http: httpx.AsyncClient
    budget: RunBudget
    run_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    evidence: EvidenceStore = field(default_factory=EvidenceStore)
    events: asyncio.Queue[ProgressEvent] = field(default_factory=asyncio.Queue)
    tool_calls: int = 0
    failed_sources: int = 0
    source_stats: dict[str, SourceStats] = field(default_factory=dict)
    guardrail_trips: list[str] = field(default_factory=list)
    user_id: str = "anonymous"  # trusted identity, set by the API layer, never by the model
    # What this caller may do (policy/rbac.yaml). Set by the API from a verified token;
    # the CLI, notebooks and evals run as the local operator.
    principal: Principal = field(default_factory=local_principal)
    access_denials: list[str] = field(default_factory=list)

    # ------------------------------------------------------------ access
    def may_use_tool(self, tool: str) -> bool:
        return get_policy(self.settings.rbac_policy).may_use_tool(self.principal, tool)

    def denied(self, tool: str) -> str:
        """Record a refused tool and return the text the model sees instead of a result."""
        self.access_denials.append(f"{self.principal.role}: {tool}")
        return (
            f"PERMISSION_DENIED: the signed-in user's role ({self.principal.role}) "
            f"may not use {tool}. Continue without it; do not retry."
        )

    def authorize_agent(self, agent: Agent[Any]) -> Agent[Any]:
        """Agent-build check: hand the agent only the tools this role may use."""
        allowed = [t for t in agent.tools if self.may_use_tool(getattr(t, "name", ""))]
        if len(allowed) == len(agent.tools):
            return agent
        removed = sorted(getattr(t, "name", "?") for t in agent.tools if t not in allowed)
        self.access_denials += [f"{self.principal.role}: {name} (removed)" for name in removed]
        if not allowed:
            raise AccessDeniedError(
                f"role {self.principal.role} may not use any tool of {agent.name}"
            )
        return agent.clone(tools=allowed)

    # ------------------------------------------------------------ progress
    def emit(self, message: str, kind: str = "status") -> None:
        self.events.put_nowait(ProgressEvent(type=kind, message=message))  # type: ignore[arg-type]

    def warn(self, message: str) -> None:
        self.emit(message, "warning")

    def stats_for(self, source: SourceKind) -> SourceStats:
        return self.source_stats.setdefault(source.value, SourceStats())

    # ------------------------------------------------------------- running
    async def run_agent(
        self,
        agent: Agent[Any],
        input: str,
        *,
        max_turns: int | None = None,
        session: Session | None = None,
    ) -> RunResult:
        """The single choke point for every agent invocation.

        Enforces the deadline and cost budget, records token usage, and applies
        consistent tracing settings. Workflows never call `Runner.run` directly.
        """
        self.budget.check()
        agent = self.authorize_agent(agent)
        result = await Runner.run(
            agent,
            input,
            context=self,
            max_turns=max_turns or self.settings.max_turns,
            session=session,
            run_config=RunConfig(
                trace_include_sensitive_data=self.settings.trace_include_sensitive_data,
                workflow_name="research",
                group_id=self.run_id,
                # Sequential tool calls when recording/replaying, so request order is stable.
                tool_execution=ToolExecutionConfig(max_function_tool_concurrency=1)
                if self.settings.uses_cassette
                else None,
            ),
        )
        self.budget.record_usage(result.context_wrapper.usage)
        self.budget.check_cost()
        return result
