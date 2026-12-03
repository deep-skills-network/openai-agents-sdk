"""M06 exercise: a token-bucket rate limiter and a job lifecycle state machine."""

from __future__ import annotations

from collections.abc import Callable


class TokenBucket:
    """Token-bucket limiter: `capacity` burst, refilling at `refill_per_s` tokens per second.

    - starts full
    - `allow(cost=1.0)` returns True and spends `cost` tokens if available, else False
    - refills continuously based on `clock()` (seconds, monotonic), capped at capacity
    - must use only the injected `clock` (tests control time)
    """

    def __init__(self, capacity: float, refill_per_s: float, clock: Callable[[], float]) -> None:
        raise NotImplementedError

    def allow(self, cost: float = 1.0) -> bool:
        raise NotImplementedError


class InvalidTransition(ValueError):
    pass


TERMINAL = {"succeeded", "failed", "cancelled"}


def next_state(state: str, event: str) -> str:
    """Job lifecycle for long-running research (topology B).

    Allowed transitions:
        queued            --start-->     running
        queued            --cancel-->    cancelled
        running           --pause-->     awaiting_approval
        awaiting_approval --approve-->   running
        awaiting_approval --reject-->    cancelled
        running           --succeed-->   succeeded
        running           --fail-->      retrying
        retrying          --start-->     running
        retrying          --give_up-->   failed
        running           --cancel-->    cancelled
    Everything else, including any event on a terminal state, raises InvalidTransition.
    """
    raise NotImplementedError
