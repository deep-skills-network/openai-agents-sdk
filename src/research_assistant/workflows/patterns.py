"""The workflow patterns, from least to most autonomous.

Each class is deliberately short: the shared steps live in `base.py`, so the
differences between patterns are visible at a glance. Compare them with
`uv run python -m evals.run --workflow all` before choosing one.

| Workflow      | Pattern                  | Who decides the steps?      |
|---------------|--------------------------|-----------------------------|
| single        | Augmented LLM            | the model, inside one agent |
| chain         | Prompt chaining          | code (fixed sequence)       |
| routing       | Routing                  | a classifier, then code     |
| parallel      | Parallelisation          | code, concurrently          |
| orchestrator  | Orchestrator-workers     | a manager model             |
| evaluator     | Evaluator-optimizer      | code loop + judge model     |
"""

from __future__ import annotations

from typing import ClassVar

from agents import InputGuardrailTripwireTriggered

from research_assistant import team
from research_assistant.context import ResearchContext
from research_assistant.guardrails import citation_problems
from research_assistant.schemas import Critique, Report, RouteDecision, SourceKind
from research_assistant.workflows.base import (
    NoEvidenceError,
    OutOfScopeError,
    Workflow,
    plan,
    research,
    research_parallel,
    write,
)


class SingleAgent(Workflow):
    name: ClassVar[str] = "single"
    pattern: ClassVar[str] = "Augmented LLM"
    description: ClassVar[str] = (
        "One agent with search tools decides what to search and writes the brief."
    )

    async def run(self, ctx: ResearchContext, query: str) -> Report:
        ctx.emit("Single agent researching with tools...")
        try:
            result = await ctx.run_agent(team.assistant(ctx.models), query)
        except InputGuardrailTripwireTriggered as exc:
            raise OutOfScopeError(str(exc.guardrail_result.output.output_info["reason"])) from exc
        if not ctx.evidence.all():
            raise NoEvidenceError("The agent produced a report without retrieving any evidence.")
        return result.final_output


class PromptChain(Workflow):
    name: ClassVar[str] = "chain"
    pattern: ClassVar[str] = "Prompt chaining"
    description: ClassVar[str] = (
        "Plan -> research each task in sequence -> write, with typed hand-offs."
    )

    async def run(self, ctx: ResearchContext, query: str) -> Report:
        tasks = await plan(ctx, query)
        findings = []
        for i, task in enumerate(tasks, 1):
            ctx.budget.check()  # gate between chain steps
            ctx.emit(f"[{i}/{len(tasks)}] {task.source.value}: {task.query}")
            findings.append(await research(ctx, task))
        if not ctx.evidence.all():
            raise NoEvidenceError("Every search failed or returned nothing.")
        ctx.emit("Writing report...")
        return await write(ctx, query, findings)


class Routing(Workflow):
    name: ClassVar[str] = "routing"
    pattern: ClassVar[str] = "Routing"
    description: ClassVar[str] = "Classify the question, then research only the relevant sources."

    async def run(self, ctx: ResearchContext, query: str) -> Report:
        decision = await route(ctx, query)
        tasks = await plan(ctx, query, decision.sources)
        findings = await research_parallel(ctx, tasks)
        ctx.emit("Writing report...")
        return await write(ctx, query, findings)


class Parallel(Workflow):
    name: ClassVar[str] = "parallel"
    pattern: ClassVar[str] = "Parallelisation (sectioning)"
    description: ClassVar[str] = (
        "Research all planned tasks concurrently, tolerating partial failure."
    )

    async def run(self, ctx: ResearchContext, query: str) -> Report:
        tasks = await plan(ctx, query)
        ctx.emit(
            f"Researching {len(tasks)} tasks in parallel "
            f"(max {ctx.settings.effective_concurrency})..."
        )
        findings = await research_parallel(ctx, tasks)
        ctx.emit("Writing report...")
        return await write(ctx, query, findings)


class Orchestrator(Workflow):
    name: ClassVar[str] = "orchestrator"
    pattern: ClassVar[str] = "Orchestrator-workers"
    description: ClassVar[str] = (
        "A manager agent decides which specialist researchers to call (agents as tools)."
    )

    async def run(self, ctx: ResearchContext, query: str) -> Report:
        ctx.emit("Manager agent is delegating to specialists...")
        try:
            result = await ctx.run_agent(
                team.manager(ctx.models), query, max_turns=ctx.settings.max_turns
            )
        except InputGuardrailTripwireTriggered as exc:
            raise OutOfScopeError(str(exc.guardrail_result.output.output_info["reason"])) from exc
        report: Report = result.final_output
        if not ctx.evidence.all():
            raise NoEvidenceError("The manager produced a report without any evidence.")
        if problems := citation_problems(report, set(ctx.evidence.items)):
            ctx.guardrail_trips.append(f"manager report: {problems}")
            ctx.warn(f"Manager report has grounding problems: {problems}")
        return report


class EvaluatorOptimizer(Workflow):
    name: ClassVar[str] = "evaluator"
    pattern: ClassVar[str] = "Evaluator-optimizer"
    description: ClassVar[str] = (
        "Route + parallel research, then a bounded write -> critique -> revise loop."
    )

    async def run(self, ctx: ResearchContext, query: str) -> Report:
        decision = await route(ctx, query)
        tasks = await plan(ctx, query, decision.sources)
        findings = await research_parallel(ctx, tasks)
        ctx.emit("Writing first draft...")
        report = await write(ctx, query, findings)
        while True:
            critique = await critique_report(ctx, query, report)
            ctx.emit(f"Reviewer: {critique.verdict} (score {critique.score}/5)")
            if critique.verdict == "accept":
                return report
            if not ctx.budget.reserve_refinement():
                ctx.warn(
                    "Refinement budget exhausted; returning best draft. Issues: "
                    + "; ".join(critique.issues)
                )
                return report
            ctx.emit(
                f"Revising (round {ctx.budget.refinements_used}): " + "; ".join(critique.issues)
            )
            report = await write(ctx, query, findings, feedback=critique.issues)


# ------------------------------------------------------------------ helpers


async def route(ctx: ResearchContext, query: str) -> RouteDecision:
    result = await ctx.run_agent(team.router(ctx.models), query)
    decision: RouteDecision = result.final_output
    if not decision.in_scope:
        raise OutOfScopeError(decision.reason)
    ctx.emit(f"Routed to: {', '.join(s.value for s in decision.sources)} ({decision.reason})")
    return decision


async def critique_report(ctx: ResearchContext, query: str, report: Report) -> Critique:
    """Deterministic checks first (free, certain), then the LLM reviewer."""
    import json

    hard = citation_problems(report, set(ctx.evidence.items))
    result = await ctx.run_agent(
        team.evaluator(ctx.models),
        json.dumps(
            {
                "query": query,
                "report": report.model_dump(),
                "evidence_ids": sorted(ctx.evidence.items),
            }
        ),
    )
    critique: Critique = result.final_output
    if hard:
        critique = Critique(
            verdict="revise", score=min(critique.score, 2), issues=[*hard, *critique.issues][:8]
        )
    return critique


WORKFLOWS: dict[str, Workflow] = {
    w.name: w
    for w in (
        SingleAgent(),
        PromptChain(),
        Routing(),
        Parallel(),
        Orchestrator(),
        EvaluatorOptimizer(),
    )
}

__all__ = ["WORKFLOWS", "SourceKind"]
