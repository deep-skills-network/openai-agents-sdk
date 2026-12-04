from __future__ import annotations

import pytest
from grading import attempt, load
from pydantic import ValidationError

from research_assistant.schemas import SearchTask, SourceKind

pytestmark = pytest.mark.module
ex = load(__file__, "exercise_m02")

GOOD = dict(
    options=["pgvector", "managed vector DB"],
    chosen="pgvector",
    confidence="medium",
    rationale="Data already lives in Postgres; volumes are modest.",
)


def test_recommendation_valid() -> None:
    assert attempt(ex.Recommendation, **GOOD).chosen == "pgvector", (
        "a valid recommendation must parse"
    )


@pytest.mark.parametrize(
    "override",
    [
        {"chosen": "elasticsearch"},
        {"options": ["pgvector"], "chosen": "pgvector"},
        {"confidence": "certain"},
        {"rationale": "because"},
    ],
    ids=[
        "chosen-not-in-options",
        "fewer-than-two-options",
        "unknown-confidence",
        "short-rationale",
    ],
)
def test_recommendation_rejects(override: dict) -> None:
    with pytest.raises(ValidationError):
        attempt(ex.Recommendation, **{**GOOD, **override})


def T(source: str, query: str) -> SearchTask:  # noqa: N802
    return SearchTask(source=SourceKind(source), query=query, reason="r")


def test_enforce_plan_policy_dedupe_order_cap() -> None:
    tasks = [
        T("web", "Agent frameworks"),
        T("papers", "agent evaluation survey"),
        T("web", "  agent   FRAMEWORKS "),
        T("github", "agent sdk python"),
        T("web", "agent limitations"),
        T("github", "graph agents"),
    ]
    out = attempt(
        ex.enforce_plan, tasks, allowed_sources={SourceKind.WEB, SourceKind.GITHUB}, max_tasks=3
    )
    assert [t.query for t in out] == [
        "Agent frameworks",
        "agent sdk python",
        "agent limitations",
    ], (
        f"drop disallowed sources, then duplicates (case/whitespace-insensitive), keep order, "
        f"then cap; got {[t.query for t in out]}"
    )


def test_enforce_plan_zero_and_empty() -> None:
    assert (
        attempt(ex.enforce_plan, [T("web", "x y")], allowed_sources={SourceKind.WEB}, max_tasks=0)
        == []
    ), "a zero budget allows no tasks"
    assert attempt(ex.enforce_plan, [], allowed_sources={SourceKind.WEB}, max_tasks=5) == [], (
        "an empty plan stays empty"
    )
