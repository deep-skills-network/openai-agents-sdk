from __future__ import annotations

from datetime import date

import pytest
from grading import attempt, load

pytestmark = pytest.mark.module
ex = load(__file__, "exercise_m08")

BASE = {"pass_rate": 1.0, "avg_cost_usd": 0.010}


def test_clean_candidate_ships() -> None:
    ship, reasons = attempt(ex.release_decision, {"pass_rate": 0.99, "avg_cost_usd": 0.0110}, BASE)
    assert ship is True and reasons == []


def test_blocks_with_every_reason() -> None:
    ship, reasons = attempt(ex.release_decision, {"pass_rate": 0.90, "avg_cost_usd": 0.0130}, BASE)
    assert ship is False
    assert sorted(r.split(":")[0].split()[0] for r in reasons) == [
        "cost",
        "pass_rate",
        "regression",
    ]


def test_regression_alone_blocks() -> None:
    ship, reasons = attempt(
        ex.release_decision, {"pass_rate": 0.96, "avg_cost_usd": 0.010}, BASE, min_pass_rate=0.9
    )
    assert ship is False and reasons[0].startswith("regression")


def test_zero_baseline_cost() -> None:
    ship, reasons = attempt(
        ex.release_decision,
        {"pass_rate": 1.0, "avg_cost_usd": 0.001},
        {"pass_rate": 1.0, "avg_cost_usd": 0.0},
    )
    assert ship is False and reasons[0].startswith("cost")


@pytest.mark.parametrize(
    ("current", "today", "expected"),
    [
        ("2026.12.0", date(2026, 12, 3), "2026.12.1"),
        ("2026.12.9", date(2026, 12, 31), "2026.12.10"),
        ("2026.11.4", date(2026, 12, 1), "2026.12.0"),
        ("2026.12.3", date(2027, 3, 1), "2027.03.0"),
    ],
)
def test_next_prompt_version(current: str, today: date, expected: str) -> None:
    assert attempt(ex.next_prompt_version, current, today) == expected


@pytest.mark.parametrize("bad", ["2026.12", "v2026.12.0", "2026.13.0", "2026.12.x", ""])
def test_next_prompt_version_rejects(bad: str) -> None:
    with pytest.raises(ValueError):
        attempt(ex.next_prompt_version, bad, date(2026, 12, 3))
