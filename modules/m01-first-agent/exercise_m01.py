"""M01 exercise: the solution ladder and your first function tool."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from agents import FunctionTool

Rung = Literal["rules", "classical_ml", "single_llm_call", "workflow", "agent"]


@dataclass(frozen=True)
class TaskProfile:
    rules_suffice: bool  # can deterministic code / rules solve it?
    needs_language_understanding: bool  # free text in, judgement on language needed?
    single_call_suffices: bool  # one prompt + one response is enough?
    steps_known_in_advance: bool  # can you write the steps down before seeing the input?
    external_side_effects: bool  # sends, writes, pays, deletes outside the system?
    error_cost: Literal["low", "high"]


def choose_solution(profile: TaskProfile) -> Rung:
    """Return the cheapest adequate rung of the ladder:
    rules -> classical_ml -> single_llm_call -> workflow -> agent.
    """
    raise NotImplementedError


def needs_human_approval(profile: TaskProfile) -> bool:
    """True when the task has external side effects AND a high cost of error."""
    raise NotImplementedError


def reading_time_minutes(text: str, words_per_minute: int = 230) -> int:
    """Whole minutes to read `text`, rounded up, minimum 1.

    Raise ValueError if words_per_minute <= 0.
    """
    raise NotImplementedError


# TODO: turn the function above into an agent tool called `estimate_reading_time`.
# Use @function_tool on a function with parameters (text: str, words_per_minute: int = 230),
# and write a docstring that tells the model when to use it and what it returns.
estimate_reading_time: FunctionTool | None = None
