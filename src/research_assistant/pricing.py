"""Token pricing used for cost estimates and budgets.

Prices change. Each entry records when it was verified and where; re-check
before teaching and update `PRICES_VERIFIED_ON`. Unknown models are priced at
zero *and flagged* so a missing entry cannot silently disable cost budgets.
"""

from __future__ import annotations

from dataclasses import dataclass

PRICES_VERIFIED_ON = "2026-12-03"
PRICES_SOURCE = "https://developers.openai.com/docs/models/gpt-6-luna"


@dataclass(frozen=True)
class Price:
    input_per_m: float
    output_per_m: float
    cached_input_per_m: float


# USD per 1M tokens, standard (uncached) rates for prompts under 272K tokens.
PRICES: dict[str, Price] = {
    "gpt-6-luna": Price(input_per_m=0.10, output_per_m=0.50, cached_input_per_m=0.01),
}

FREE_PREFIXES = ("scripted", "ollama:", "local:")


def is_priced(model: str) -> bool:
    return model in PRICES or model.startswith(FREE_PREFIXES)


def estimate_cost_usd(
    model: str, input_tokens: int, output_tokens: int, cached_input_tokens: int = 0
) -> float:
    """Replayed runs ("replay:<model>") are priced as the live model that was recorded:
    the number shows what the run cost when it was recorded, not what replay costs (0)."""
    model = model.removeprefix("replay:")
    if model.startswith(FREE_PREFIXES):
        return 0.0
    price = PRICES.get(model)
    if price is None:
        return 0.0
    uncached = max(0, input_tokens - cached_input_tokens)
    return (
        uncached * price.input_per_m
        + cached_input_tokens * price.cached_input_per_m
        + output_tokens * price.output_per_m
    ) / 1_000_000
