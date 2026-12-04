from __future__ import annotations

import asyncio
import time

import pytest
from grading import attempt, attempt_async, load, scripted_settings

from research_assistant.playground import sandbox
from research_assistant.schemas import Critique, Report, SourceKind
from research_assistant.workflows import WORKFLOWS
from research_assistant.workflows.patterns import critique_report

pytestmark = pytest.mark.module
ex = load(__file__, "exercise_m03")
W, G, P = SourceKind.WEB, SourceKind.GITHUB, SourceKind.PAPERS


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("Best practices for agent observability", [W]),
        ("Compare open-source agent frameworks", [W, G]),
        ("Academic SURVEY of agent evaluation on GitHub", [W, G, P]),
        ("Which papers study prompt injection?", [W, P]),
    ],
)
def test_route_by_rules(query: str, expected: list) -> None:
    got = attempt(ex.route_by_rules, query)
    assert got == expected, (
        f"{query!r}: expected {[s.value for s in expected]}, got {[s.value for s in got]} "
        "(web always first, then github, then papers; match keywords case-insensitively)"
    )


def C(verdict: str, score: int, issues: list[str]) -> Critique:  # noqa: N802
    return Critique(verdict=verdict, score=score, issues=issues)  # type: ignore[arg-type]


def test_vote_majority_and_issue_order() -> None:
    out = attempt(
        ex.vote,
        [
            C("revise", 2, ["missing trade-offs", "few sources"]),
            C("accept", 4, []),
            C("revise", 3, ["missing trade-offs"]),
        ],
    )
    assert out.verdict == "revise", "2 of 3 reviewers said revise: the majority wins"
    assert out.score == 3, "score is the rounded mean (2 + 4 + 3) / 3 = 3"
    assert out.issues == ["missing trade-offs", "few sources"], (
        "issues are unique, ordered by how many reviewers raised them"
    )


def test_vote_tie_is_conservative() -> None:
    out = attempt(ex.vote, [C("accept", 5, []), C("revise", 2, ["x"])])
    assert out.verdict == "revise", "a tie is not a strict majority: be conservative and revise"


def test_vote_accept_and_empty() -> None:
    assert (
        attempt(ex.vote, [C("accept", 5, []), C("accept", 4, []), C("revise", 3, ["y"])]).verdict
        == "accept"
    ), "2 of 3 accepted: a strict majority accepts"
    with pytest.raises(ValueError):
        attempt(ex.vote, [])


# ------------------------------------------- Parts C and D: patterns built with the SDK

QUERY_WEB_ONLY = "Best practices for agent observability"


def _record_agents(ctx, delay: float = 0.0) -> list[str]:
    """Wrap the run context's choke point to record which agents run (and optionally slow them)."""
    names: list[str] = []
    original = ctx.run_agent

    async def tracked(agent, input, **kw):
        names.append(agent.name)
        if delay:
            await asyncio.sleep(delay)
        return await original(agent, input, **kw)

    ctx.run_agent = tracked
    return names


async def test_rules_routing_skips_the_router_model() -> None:
    async with sandbox(scripted_settings()) as ctx:
        names = _record_agents(ctx)
        report = await attempt_async(ex.RulesRouting().run, ctx, QUERY_WEB_ONLY)
        ids = sorted(ctx.evidence.items)
    assert isinstance(report, Report), "return the Report produced by `write`"
    assert "Router" not in names, f"rules routing must not call the LLM router; agents run: {names}"
    assert names[0] == "Planner" and names[-1] == "Writer", (
        f"expected planner → researchers → writer, got {names}"
    )
    assert ids and all(i.startswith("W") for i in ids), (
        f"this query routes to web only, so all evidence should be web (W*); got {ids}"
    )


async def test_review_with_votes_runs_reviewers_concurrently() -> None:
    async with sandbox(scripted_settings()) as ctx:
        report = await WORKFLOWS["chain"].run(ctx, QUERY_WEB_ONLY)
        names = _record_agents(ctx, delay=0.2)
        start = time.perf_counter()
        verdict = await attempt_async(ex.review_with_votes, ctx, QUERY_WEB_ONLY, report, 3)
        elapsed = time.perf_counter() - start
        ran = list(names)
        single = await critique_report(ctx, QUERY_WEB_ONLY, report)
    assert ran.count("Evaluator") == 3, f"run exactly n=3 evaluator agents; ran {ran}"
    assert elapsed < 0.45, (
        f"3 reviews of 0.2 s each took {elapsed:.2f} s: run them concurrently with asyncio.gather"
    )
    assert isinstance(verdict, Critique), "return the voted Critique"
    assert verdict.verdict == single.verdict and set(verdict.issues) == set(single.issues), (
        "identical reviewers must vote to the same verdict and issues as one review"
    )


async def test_review_with_votes_rejects_zero() -> None:
    async with sandbox(scripted_settings()) as ctx:
        report = await WORKFLOWS["chain"].run(ctx, QUERY_WEB_ONLY)
        with pytest.raises(ValueError):
            await attempt_async(ex.review_with_votes, ctx, QUERY_WEB_ONLY, report, 0)
