from __future__ import annotations

import pytest
from grading import attempt, load

pytestmark = pytest.mark.module
ex = load(__file__, "exercise_m06")


class Clock:
    def __init__(self) -> None:
        self.t = 100.0

    def __call__(self) -> float:
        return self.t


def test_bucket_burst_then_refill() -> None:
    clock = Clock()
    bucket = attempt(ex.TokenBucket, capacity=3, refill_per_s=1.0, clock=clock)
    assert [bucket.allow() for _ in range(4)] == [True, True, True, False], (
        "a full bucket allows `capacity` requests in a burst, then refuses"
    )
    clock.t += 0.5
    assert bucket.allow() is False, "after 0.5 s at 1 token/s there is only half a token"
    clock.t += 0.5
    assert bucket.allow() is True, "after 1 s one whole token has refilled"


def test_bucket_caps_and_costs() -> None:
    clock = Clock()
    bucket = attempt(ex.TokenBucket, capacity=2, refill_per_s=10.0, clock=clock)
    clock.t += 100  # long idle must not exceed capacity
    assert bucket.allow(cost=2) is True, "a long idle refills up to capacity (2), never beyond"
    assert bucket.allow(cost=0.5) is False, "the bucket is empty after spending 2"
    clock.t += 0.05
    assert bucket.allow(cost=0.5) is True, "0.05 s at 10 tokens/s refills 0.5 tokens"


HAPPY = [
    ("queued", "start", "running"),
    ("running", "pause", "awaiting_approval"),
    ("awaiting_approval", "approve", "running"),
    ("running", "fail", "retrying"),
    ("retrying", "start", "running"),
    ("running", "succeed", "succeeded"),
]


@pytest.mark.parametrize(
    ("state", "event", "expected"),
    [
        *HAPPY,
        ("queued", "cancel", "cancelled"),
        ("awaiting_approval", "reject", "cancelled"),
        ("retrying", "give_up", "failed"),
        ("running", "cancel", "cancelled"),
    ],
)
def test_valid_transitions(state: str, event: str, expected: str) -> None:
    got = attempt(ex.next_state, state, event)
    assert got == expected, f"{state} --{event}--> expected {expected!r}, got {got!r}"


@pytest.mark.parametrize(
    ("state", "event"),
    [
        ("queued", "succeed"),
        ("running", "approve"),
        ("succeeded", "start"),
        ("failed", "start"),
        ("cancelled", "cancel"),
        ("unknown", "start"),
    ],
)
def test_invalid_transitions(state: str, event: str) -> None:
    with pytest.raises(ex.InvalidTransition):
        attempt(ex.next_state, state, event)
