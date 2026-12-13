"""Workflow contract and shared steps.

A workflow turns a query into a `Report` using a `ResearchContext`. It
reports progress through `ctx.emit` and raises typed errors; the service
layer turns those into outcomes, metrics and stored runs.
"""

from __future__ import annotations

import asyncio
import json
from abc import ABC, abstractmethod
from typing import ClassVar

from agents import OutputGuardrailTripwireTriggered

from research_assistant import team
from research_assistant.context import ResearchContext
from research_assistant.llm.cassette import CassetteMissError
from research_assistant.schemas import Finding, Report, ResearchPlan, SearchTask, SourceKind


class WorkflowError(RuntimeError):
    """Base for expected, user-explainable workflow failures."""


class OutOfScopeError(WorkflowError):
    pass


class NoEvidenceError(WorkflowError):
    pass


class GroundingError(WorkflowError):
    pass


class Workflow(ABC):
    name: ClassVar[str]
    pattern: ClassVar[str]
    description: ClassVar[str]

    @abstractmethod
    async def run(self, ctx: ResearchContext, query: str) -> Report: ...


# ----------------------------------------------------------- shared steps


async def plan(
    ctx: ResearchContext, query: str, sources: list[SourceKind] | None = None
) -> list[SearchTask]:
    sources = sources or list(SourceKind)
    # Agent-build check: never plan a search on a source this role may not use.
    allowed_sources = [s for s in sources if ctx.may_use_tool(f"search_{s.value}")]
    if len(allowed_sources) < len(sources):
        skipped = sorted(s.value for s in sources if s not in allowed_sources)
        ctx.access_denials += [f"{ctx.principal.role}: search_{s} (not planned)" for s in skipped]
        ctx.warn(f"Your role ({ctx.principal.role}) cannot search: {', '.join(skipped)}.")
    if not allowed_sources:
        raise NoEvidenceError(f"Role {ctx.principal.role} may not search any requested source.")
    sources = allowed_sources
    request = {
        "query": query,
        "sources": [s.value for s in sources],
        "max_tasks": ctx.settings.max_searches,
    }
    result = await ctx.run_agent(team.planner(ctx.models), json.dumps(request))
    plan_: ResearchPlan = result.final_output
    tasks = [t for t in plan_.tasks if t.source in sources]
    allowed = ctx.budget.allowed_searches(len(tasks))
    if allowed < len(tasks):
        ctx.warn(f"Planner proposed {len(tasks)} searches; budget allows {allowed}. Truncating.")
    tasks = tasks[:allowed]
    if not tasks:
        raise NoEvidenceError("No search tasks could be planned within budget.")
    ctx.emit(
        f"Planned {len(tasks)} searches: " + "; ".join(f"{t.source.value}:{t.query}" for t in tasks)
    )
    return tasks


async def research(ctx: ResearchContext, task: SearchTask) -> Finding:
    result = await ctx.run_agent(
        team.researcher(ctx.models, task.source),
        json.dumps({"task": task.model_dump(mode="json")}),
        max_turns=4,
    )
    return result.final_output


async def research_parallel(ctx: ResearchContext, tasks: list[SearchTask]) -> list[Finding]:
    """Fan-out/fan-in with bounded concurrency, per-task deadlines and partial failure."""
    sem = asyncio.Semaphore(ctx.settings.effective_concurrency)
    per_task_timeout = min(ctx.settings.tool_timeout_s * 3, max(1.0, ctx.budget.remaining_s))

    async def one(task: SearchTask) -> Finding:
        async with sem:
            async with asyncio.timeout(per_task_timeout):
                return await research(ctx, task)

    results = await asyncio.gather(*(one(t) for t in tasks), return_exceptions=True)
    findings: list[Finding] = []
    for task, res in zip(tasks, results, strict=True):
        if isinstance(res, BaseException):
            if isinstance(res, asyncio.CancelledError | CassetteMissError):
                raise res  # cancellation and replay misses must never look like a failed source
            ctx.failed_sources += 1
            ctx.warn(f"Task '{task.query}' failed: {type(res).__name__}: {res}")
        else:
            findings.append(res)
    if not ctx.evidence.all():
        raise NoEvidenceError("All research tasks failed or returned nothing.")
    ctx.emit(
        f"Research finished: {len(findings)}/{len(tasks)} tasks, {len(ctx.evidence.all())} sources."
    )
    return findings


async def write(
    ctx: ResearchContext, query: str, findings: list[Finding], feedback: list[str] | None = None
) -> Report:
    """Write a report. On a grounding tripwire, retry once with feedback, then fail closed."""
    attempt_feedback = list(feedback or [])
    for attempt in (1, 2):
        try:
            result = await ctx.run_agent(
                team.writer(ctx.models), team.writer_input(query, findings, ctx, attempt_feedback)
            )
            return result.final_output
        except OutputGuardrailTripwireTriggered as exc:
            problems = exc.guardrail_result.output.output_info.get("problems", [])
            ctx.guardrail_trips.append(f"citation_guardrail (attempt {attempt}): {problems}")
            ctx.warn(f"Report failed grounding check: {problems}")
            attempt_feedback = [
                *attempt_feedback,
                *problems,
                "Only cite ids present in the evidence.",
            ]
    raise GroundingError("Report could not be grounded in the retrieved evidence.")
