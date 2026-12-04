from __future__ import annotations

import asyncio
import time

import pytest
from grading import attempt, attempt_async, load
from pydantic import ValidationError

pytestmark = pytest.mark.module
ex = load(__file__, "exercise_m00")


def test_hit_valid_and_stripped() -> None:
    hit = attempt(ex.SearchHit, title="  Agents SDK ", url="https://example.com", score=0.5)
    assert hit.title == "Agents SDK", "strip surrounding whitespace from the title"


@pytest.mark.parametrize(
    "kwargs",
    [
        {"title": "x", "url": "http://example.com", "score": 0.5},
        {"title": "x", "url": "ftp://example.com", "score": 0.5},
        {"title": "   ", "url": "https://example.com", "score": 0.5},
        {"title": "x", "url": "https://example.com", "score": 1.5},
        {"title": "x", "url": "https://example.com", "score": -0.1},
    ],
    ids=["http-url", "ftp-url", "blank-title", "score-above-1", "score-below-0"],
)
def test_hit_rejects_invalid(kwargs: dict) -> None:
    with pytest.raises(ValidationError):
        attempt(ex.SearchHit, **kwargs)


def _fetcher(delay: float, value: object, tracker: dict, fail: bool = False):
    async def run() -> object:
        tracker["now"] += 1
        tracker["max"] = max(tracker["max"], tracker["now"])
        try:
            await asyncio.sleep(delay)
            if fail:
                raise RuntimeError("boom")
            return value
        finally:
            tracker["now"] -= 1

    return run


async def test_fetch_all_bounded_ordered_and_concurrent() -> None:
    tracker = {"now": 0, "max": 0}
    fetchers = [_fetcher(0.1, i, tracker) for i in range(8)]
    start = time.monotonic()
    results, errors = await attempt_async(ex.fetch_all, fetchers, max_concurrency=3, timeout_s=1)
    elapsed = time.monotonic() - start
    assert results == list(range(8)), "results must be in input order, one per fetcher"
    assert errors == [], f"no fetcher failed, so errors should be empty; got {errors}"
    assert tracker["max"] <= 3, "more fetchers ran at once than allowed"
    assert elapsed < 0.6, "fetchers did not run concurrently"


async def test_fetch_all_partial_failure_and_timeout() -> None:
    tracker = {"now": 0, "max": 0}
    fetchers = [
        _fetcher(0.01, "a", tracker),
        _fetcher(0.01, "b", tracker, fail=True),
        _fetcher(2.0, "c", tracker),
        _fetcher(0.01, "d", tracker),
    ]
    results, errors = await attempt_async(ex.fetch_all, fetchers, max_concurrency=4, timeout_s=0.2)
    assert results == ["a", None, None, "d"], (
        f"failed and timed-out fetchers yield None, others keep their place; got {results}"
    )
    assert sorted(e.split(":")[0] for e in errors) == ["1", "2"], (
        f"one error entry per failure, starting with its index ('1: ...'); got {errors}"
    )
    assert any("Timeout" in e for e in errors), "name the exception type, e.g. '2: TimeoutError'"
