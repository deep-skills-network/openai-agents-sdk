"""M04 exercise: a deterministic evaluator, judge calibration and error bars."""

from __future__ import annotations

from research_assistant.schemas import Report


def missing_sections(report: Report, required: list[str]) -> list[str]:
    """Return the required section headings that the report lacks.

    Comparison is case-insensitive and ignores surrounding whitespace.
    Keep the order of `required`.
    """
    raise NotImplementedError


def cohen_kappa(rater_a: list[bool], rater_b: list[bool]) -> float:
    """Cohen's kappa for two raters giving pass/fail labels to the same items.

    Raise ValueError if the lists are empty or have different lengths.
    If expected agreement is 1.0 (both raters constant and identical), return 1.0.
    """
    raise NotImplementedError


def wilson_interval(passes: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """Wilson score interval for a pass rate of passes/n. Returns (low, high) in [0, 1].

    Raise ValueError if n <= 0 or passes is outside [0, n].
    """
    raise NotImplementedError
