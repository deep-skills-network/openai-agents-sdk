from __future__ import annotations

import pytest
from grading import attempt, load

pytestmark = pytest.mark.module
ex = load(__file__, "exercise_m07")


def R(status: str, d: float, c: float) -> dict:  # noqa: N802
    return {"status": status, "duration_s": d, "cost_usd": c}


RECORDS = (
    [R("succeeded", float(i), 0.01) for i in range(1, 17)]  # durations 1..16
    + [R("degraded", 30.0, 0.02), R("failed", 40.0, 0.03)]
    + [R("rejected", 0.0, 0.0), R("rejected", 0.0, 0.0)]
)


def test_compute_slis() -> None:
    s = attempt(ex.compute_slis, RECORDS)
    assert s["runs"] == 20, "runs counts every record"
    assert s["served"] == 18, (
        "served excludes rejected runs (a correct refusal is not traffic served)"
    )
    assert s["success_rate"] == pytest.approx(17 / 18), (
        "success_rate = (succeeded + degraded) / served: a degraded run was still served"
    )
    assert s["degraded_rate"] == pytest.approx(1 / 18), "degraded_rate = degraded / served"
    assert s["p95_duration_s"] == 40.0, (
        "p95 over SERVED runs, nearest rank: sorted[ceil(0.95 * n) - 1] = sorted[17], the largest"
    )
    assert s["avg_cost_usd"] == pytest.approx((16 * 0.01 + 0.02 + 0.03) / 20), (
        "average cost over ALL runs: rejected runs can still cost money"
    )


def test_p95_nearest_rank_on_twenty() -> None:
    s = attempt(ex.compute_slis, [R("succeeded", float(i), 0.0) for i in range(1, 21)])
    assert s["p95_duration_s"] == 19.0, "nearest rank on 20 values: sorted[ceil(19) - 1] = 19"


def test_empty_and_all_rejected() -> None:
    empty = attempt(ex.compute_slis, [])
    assert empty["runs"] == 0 and empty["success_rate"] == 0.0 and empty["avg_cost_usd"] == 0.0, (
        "no records: return zeros, never divide by zero"
    )
    rej = attempt(ex.compute_slis, [R("rejected", 0.0, 0.001)])
    assert rej["served"] == 0 and rej["p95_duration_s"] == 0.0 and rej["avg_cost_usd"] == 0.001, (
        "only rejected runs: nothing served (p95 0.0), but their cost still counts"
    )


BASE = {"avg_cost_usd": 0.010, "p95_duration_s": 40.0, "success_rate": 0.99}


def test_detect_regression_flags_each_dimension() -> None:
    cur = {"avg_cost_usd": 0.013, "p95_duration_s": 55.0, "success_rate": 0.95}
    msgs = attempt(ex.detect_regression, BASE, cur)
    assert sorted(m.split(":")[0] for m in msgs) == ["cost", "latency", "success_rate"], (
        f"cost +30%, p95 +37.5% and success -4 points all exceed tolerance; got {msgs}"
    )


def test_detect_regression_within_tolerance() -> None:
    cur = {"avg_cost_usd": 0.0115, "p95_duration_s": 48.0, "success_rate": 0.975}
    got = attempt(ex.detect_regression, BASE, cur)
    assert got == [], f"cost +15%, p95 +20% and success -1.5 points are within tolerance; got {got}"


def test_detect_regression_zero_baseline() -> None:
    base = {"avg_cost_usd": 0.0, "p95_duration_s": 0.0, "success_rate": 1.0}
    msgs = attempt(
        ex.detect_regression,
        base,
        {"avg_cost_usd": 0.001, "p95_duration_s": 0.0, "success_rate": 1.0},
    )
    assert [m.split(":")[0] for m in msgs] == ["cost"], (
        f"from a zero baseline, any increase is a regression (no division by zero); got {msgs}"
    )
