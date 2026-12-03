"""Execution budgets enforced in code.

A prompt that says "do at most 5 searches" is a request; this module is the
enforcement. Every workflow receives one `RunBudget` and must consult it
before spending searches, model calls, refinements or wall-clock time.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field

from agents import Usage

from research_assistant.pricing import estimate_cost_usd


class BudgetExceededError(RuntimeError):
    """Raised when a run would exceed one of its hard limits."""

    def __init__(self, limit: str, detail: str) -> None:
        super().__init__(f"budget exceeded: {limit} ({detail})")
        self.limit = limit


@dataclass
class RunBudget:
    max_searches: int
    max_refinements: int
    max_cost_usd: float
    timeout_s: float
    model: str
    started_at: float = field(default_factory=time.monotonic)

    searches_used: int = 0
    refinements_used: int = 0
    requests: int = 0
    input_tokens: int = 0
    cached_input_tokens: int = 0
    output_tokens: int = 0

    # ---------------------------------------------------------------- time
    @property
    def elapsed_s(self) -> float:
        return time.monotonic() - self.started_at

    @property
    def remaining_s(self) -> float:
        return max(0.0, self.timeout_s - self.elapsed_s)

    def check_deadline(self) -> None:
        if self.remaining_s <= 0:
            raise BudgetExceededError("timeout", f"{self.timeout_s:.0f}s")

    # ------------------------------------------------------------ searches
    def allowed_searches(self, requested: int) -> int:
        """How many of `requested` searches may still run (may be 0)."""
        return max(0, min(requested, self.max_searches - self.searches_used))

    def reserve_search(self) -> None:
        if self.searches_used >= self.max_searches:
            raise BudgetExceededError("searches", f"max {self.max_searches}")
        self.searches_used += 1

    # --------------------------------------------------------- refinements
    def reserve_refinement(self) -> bool:
        if self.refinements_used >= self.max_refinements:
            return False
        self.refinements_used += 1
        return True

    # ---------------------------------------------------------------- cost
    def record_usage(self, usage: Usage) -> None:
        self.requests += usage.requests
        self.input_tokens += usage.input_tokens
        self.output_tokens += usage.output_tokens
        details = getattr(usage, "input_tokens_details", None)
        self.cached_input_tokens += int(getattr(details, "cached_tokens", 0) or 0)

    @property
    def cost_usd(self) -> float:
        return estimate_cost_usd(
            self.model, self.input_tokens, self.output_tokens, self.cached_input_tokens
        )

    def check_cost(self) -> None:
        if self.cost_usd > self.max_cost_usd:
            raise BudgetExceededError("cost", f"${self.cost_usd:.4f} > ${self.max_cost_usd:.4f}")

    def check(self) -> None:
        """Call between stages: fail fast on time or money."""
        self.check_deadline()
        self.check_cost()
