from __future__ import annotations

import pytest
from grading import attempt, load

from research_assistant.schemas import Critique, SourceKind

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
    assert attempt(ex.route_by_rules, query) == expected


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
    assert out.verdict == "revise"
    assert out.score == 3
    assert out.issues == ["missing trade-offs", "few sources"]


def test_vote_tie_is_conservative() -> None:
    out = attempt(ex.vote, [C("accept", 5, []), C("revise", 2, ["x"])])
    assert out.verdict == "revise"


def test_vote_accept_and_empty() -> None:
    assert (
        attempt(ex.vote, [C("accept", 5, []), C("accept", 4, []), C("revise", 3, ["y"])]).verdict
        == "accept"
    )
    with pytest.raises(ValueError):
        attempt(ex.vote, [])
