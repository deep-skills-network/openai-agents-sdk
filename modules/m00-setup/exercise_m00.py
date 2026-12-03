"""M00 exercise: typed contracts and bounded concurrency.

Replace each `raise NotImplementedError` and run:
    uv run pytest modules/m00-setup -m module
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from pydantic import BaseModel


class SearchHit(BaseModel):
    """One search result as it enters our system.

    Rules:
    - `url` must start with "https://" (reject anything else)
    - `title` is stripped of surrounding whitespace and must not be empty
    - `score` is a float between 0.0 and 1.0 inclusive
    """

    title: str
    url: str
    score: float

    # TODO: add validators (field_validator / Field constraints)
    def __init__(self, **data: Any) -> None:
        raise NotImplementedError


async def fetch_all(
    fetchers: list[Callable[[], Awaitable[Any]]],
    *,
    max_concurrency: int,
    timeout_s: float,
) -> tuple[list[Any | None], list[str]]:
    """Run every fetcher concurrently, at most `max_concurrency` at a time.

    Each fetcher gets its own `timeout_s`. Return `(results, errors)` where
    `results[i]` is fetcher i's result, or None if it failed or timed out, and
    `errors` contains one string per failure starting with the index, e.g.
    "2: TimeoutError". Never raise because a single fetcher failed.
    """
    raise NotImplementedError
