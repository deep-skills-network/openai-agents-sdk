"""M03 exercise: a free router, the voting pattern, and two patterns built with the SDK.

Parts A and B are plain Python. Parts C and D compose agents with the app's shared steps; the
autograder runs them against the scripted test double, so they need no API key.
"""

from __future__ import annotations

from typing import ClassVar

from research_assistant.context import ResearchContext
from research_assistant.schemas import Critique, Report, SourceKind
from research_assistant.workflows.base import Workflow

GITHUB_WORDS = ("github", "repo", "repository", "open-source", "open source", "library", "sdk")
PAPER_WORDS = ("paper", "papers", "study", "studies", "academic", "survey", "research")


# ------------------------------------------------------- Part A: a free router


def route_by_rules(query: str) -> list[SourceKind]:
    """Deterministic router: the cheapest adequate alternative to an LLM router.

    - always include WEB
    - add GITHUB if any GITHUB_WORDS appears in the query (case-insensitive)
    - add PAPERS if any PAPER_WORDS appears (case-insensitive)
    - order: WEB, GITHUB, PAPERS; no duplicates
    """
    raise NotImplementedError


# ---------------------------------------------- Part B: parallelisation (voting)


def vote(critiques: list[Critique]) -> Critique:
    """Aggregate several independent reviews into one (parallelisation: voting).

    - verdict: "accept" only if a strict majority accepted; ties -> "revise"
    - score: the mean score, rounded to the nearest int
    - issues: unique issues ordered by how many reviewers raised them (most first),
      at most 8
    Raise ValueError for an empty list.
    """
    raise NotImplementedError


# ------------------------------------ Part C: routing without a model call, end to end


class RulesRouting(Workflow):
    """The `routing` workflow with your free router in place of the LLM router.

    Compare `Routing.run` in `workflows/patterns.py`: the only change is how sources are chosen.
    Steps: sources = route_by_rules(query); tasks = await plan(ctx, query, sources);
    findings = await research_parallel(ctx, tasks); return await write(ctx, query, findings).
    The shared steps live in `research_assistant.workflows.base`.
    """

    name: ClassVar[str] = "rules_routing"
    pattern: ClassVar[str] = "Routing (rules)"
    description: ClassVar[str] = "Keyword routing (no model call), then parallel research."

    async def run(self, ctx: ResearchContext, query: str) -> Report:
        raise NotImplementedError


# --------------------------- Part D: voting with real reviewers, run concurrently


async def review_with_votes(
    ctx: ResearchContext, query: str, report: Report, n: int = 3
) -> Critique:
    """Ask `n` independent reviewers to critique `report`, concurrently, then `vote`.

    - Each reviewer is `team.evaluator(ctx.models)`, run through `ctx.run_agent(agent, input)`
      (never `Runner.run` directly: run_agent enforces the budget and records usage).
    - The input is JSON: {"query": query, "report": report.model_dump(),
      "evidence_ids": sorted(ctx.evidence.items)}  (the same input `critique_report` sends).
    - Run the n reviews concurrently with `asyncio.gather`, then return `vote(...)` of the
      `final_output` critiques.
    - Raise ValueError if n < 1.
    """
    raise NotImplementedError
