"""M07 exercise: SLIs from run records, and regression detection."""

from __future__ import annotations

from typing import Any


def compute_slis(records: list[dict[str, Any]]) -> dict[str, float]:
    """Compute service-level indicators from run records.

    Each record has at least: status ("succeeded" | "degraded" | "rejected" | "failed"),
    duration_s (float) and cost_usd (float).

    Return a dict with:
    - "runs":            total number of records
    - "served":          records that were not "rejected"
    - "success_rate":    (succeeded + degraded) / served
    - "degraded_rate":   degraded / served
    - "p95_duration_s":  nearest-rank 95th percentile of duration_s over served runs
    - "avg_cost_usd":    mean cost_usd over ALL records (rejections can still cost money)
    If there are no served runs, success_rate, degraded_rate and p95_duration_s are 0.0.
    If there are no records at all, avg_cost_usd is 0.0.
    """
    raise NotImplementedError


def detect_regression(
    baseline: dict[str, float],
    current: dict[str, float],
    *,
    max_cost_increase_pct: float = 20.0,
    max_p95_increase_pct: float = 25.0,
    max_success_drop_pts: float = 2.0,
) -> list[str]:
    """Compare two SLI dicts (from compute_slis). Return one message per regression:

    - "cost: ..."         if avg_cost_usd rose by more than max_cost_increase_pct percent
    - "latency: ..."      if p95_duration_s rose by more than max_p95_increase_pct percent
    - "success_rate: ..." if success_rate fell by more than max_success_drop_pts percentage points
    A zero baseline for cost or latency means any increase above zero is a regression.
    Return [] if nothing regressed.
    """
    raise NotImplementedError
