"""M08 exercise: release decisions and prompt versioning."""

from __future__ import annotations

from datetime import date


def release_decision(
    candidate: dict[str, float],
    baseline: dict[str, float],
    *,
    min_pass_rate: float = 0.95,
    max_pass_rate_drop_pts: float = 2.0,
    max_cost_increase_pct: float = 15.0,
) -> tuple[bool, list[str]]:
    """Decide whether a candidate release may ship.

    `candidate` and `baseline` each have "pass_rate" (0..1) and "avg_cost_usd".
    Block (and give a reason) when:
    - candidate pass_rate < min_pass_rate                       -> reason starts "pass_rate"
    - pass rate dropped by more than max_pass_rate_drop_pts points vs baseline
                                                                -> reason starts "regression"
    - avg cost rose by more than max_cost_increase_pct percent  -> reason starts "cost"
      (a zero baseline cost means any positive candidate cost counts as a rise)
    Return (ship, reasons). Ship only if there are no reasons. Report every reason.
    """
    raise NotImplementedError


def next_prompt_version(current: str, today: date) -> str:
    """Prompt versions look like "YYYY.MM.N", e.g. "2026.12.0".

    - same year and month as `today` -> increment N
    - otherwise -> today's "YYYY.MM.0" (month zero-padded to two digits)
    Raise ValueError if `current` is not in that format.
    """
    raise NotImplementedError
