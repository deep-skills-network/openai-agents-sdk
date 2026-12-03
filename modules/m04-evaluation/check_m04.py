from __future__ import annotations

import pytest
from grading import attempt, load

from research_assistant.schemas import Report, ReportSection

pytestmark = pytest.mark.module
ex = load(__file__, "exercise_m04")


def _report(*headings: str) -> Report:
    return Report(
        title="t",
        executive_summary="s",
        sections=[ReportSection(heading=h, body="b") for h in headings],
        limitations="l",
    )


def test_missing_sections() -> None:
    r = _report("Overview", " trade-offs ")
    assert attempt(
        ex.missing_sections, r, ["Trade-offs", "Recommendation", "Overview", "Risks"]
    ) == [
        "Recommendation",
        "Risks",
    ]
    assert attempt(ex.missing_sections, r, []) == []


def test_kappa_reference_value() -> None:
    # 2x2 table: both pass 20, a-only 5, b-only 10, both fail 15 -> kappa = 0.4
    a = [True] * 20 + [True] * 5 + [False] * 10 + [False] * 15
    b = [True] * 20 + [False] * 5 + [True] * 10 + [False] * 15
    assert attempt(ex.cohen_kappa, a, b) == pytest.approx(0.4, abs=1e-9)


def test_kappa_edges() -> None:
    assert attempt(ex.cohen_kappa, [True, True], [True, True]) == 1.0
    assert attempt(
        ex.cohen_kappa, [True, False, True, False], [True, False, True, False]
    ) == pytest.approx(1.0)
    with pytest.raises(ValueError):
        attempt(ex.cohen_kappa, [True], [True, False])
    with pytest.raises(ValueError):
        attempt(ex.cohen_kappa, [], [])


@pytest.mark.parametrize(
    ("passes", "n", "low", "high"),
    [
        (17, 20, 0.6396, 0.9476),
        (19, 20, 0.7639, 0.9911),
        (0, 10, 0.0, 0.2775),
        (10, 10, 0.7225, 1.0),
    ],
)
def test_wilson(passes: int, n: int, low: float, high: float) -> None:
    lo, hi = attempt(ex.wilson_interval, passes, n)
    assert lo == pytest.approx(low, abs=1e-3)
    assert hi == pytest.approx(high, abs=1e-3)


def test_wilson_invalid() -> None:
    with pytest.raises(ValueError):
        attempt(ex.wilson_interval, 3, 0)
    with pytest.raises(ValueError):
        attempt(ex.wilson_interval, 5, 4)
