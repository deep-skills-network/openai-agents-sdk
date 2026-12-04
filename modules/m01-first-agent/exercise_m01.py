"""M01 exercise: the solution ladder, your first function tool, and your first agent.

Parts A and B are plain Python. Parts C and D use the OpenAI Agents SDK; the autograder runs them
against the scripted test double, so they need no API key.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

from agents import Agent, FunctionTool, Model

from research_assistant.schemas import Report

Rung = Literal["rules", "classical_ml", "single_llm_call", "workflow", "agent"]


@dataclass(frozen=True)
class TaskProfile:
    rules_suffice: bool  # can deterministic code / rules solve it?
    needs_language_understanding: bool  # free text in, judgement on language needed?
    single_call_suffices: bool  # one prompt + one response is enough?
    steps_known_in_advance: bool  # can you write the steps down before seeing the input?
    external_side_effects: bool  # sends, writes, pays, deletes outside the system?
    error_cost: Literal["low", "high"]


# ---------------------------------------------------------------- Part A: the ladder


def choose_solution(profile: TaskProfile) -> Rung:
    """Return the cheapest adequate rung of the ladder:
    rules -> classical_ml -> single_llm_call -> workflow -> agent.
    """
    raise NotImplementedError


def needs_human_approval(profile: TaskProfile) -> bool:
    """True when the task has external side effects AND a high cost of error."""
    raise NotImplementedError


# ---------------------------------------------------------- Part B: a function tool


def reading_time_minutes(text: str, words_per_minute: int = 230) -> int:
    """Whole minutes to read `text`, rounded up, minimum 1.

    Raise ValueError if words_per_minute <= 0.
    """
    raise NotImplementedError


# TODO: turn the function above into an agent tool called `estimate_reading_time`.
# Use @function_tool on a function with parameters (text: str, words_per_minute: int = 230),
# and write a docstring that tells the model when to use it and what it returns.
estimate_reading_time: FunctionTool | None = None


# ---------------------------------------------------------- Part C: your first agent


def build_research_agent(model: Model) -> Agent[Any]:
    """Return an `Agent` that answers research questions with cited evidence.

    - name: "Research Assistant"
    - instructions: `research_assistant.prompts.ASSISTANT`
    - model: the `model` argument (the grader passes the scripted test double)
    - tools: `search_web` and `search_github` from `research_assistant.tools.function_tools`
    - output_type: `Report`

    Lab section 3 builds the same agent.
    """
    raise NotImplementedError


# -------------------------------------------------- Part D: run it, and survive a loop


@dataclass
class Answer:
    report: Report | None  # None when the run stopped early
    model_calls: int  # model calls paid for, including on a failed run
    tool_calls: list[str] = field(default_factory=list)  # tool names, in the order requested
    stopped_early: bool = False  # True when max_turns was hit


async def ask(agent: Agent[Any], question: str, context: Any, max_turns: int = 4) -> Answer:
    """Run `agent` on `question` with `Runner.run(..., context=context, max_turns=max_turns)`.

    On success: the report, the model calls used, and the tool names from `result.new_items`
    (items whose `type` is "tool_call_item"; the name is on `item.raw_item.name`).

    If the run raises `MaxTurnsExceeded`: return `report=None`, `stopped_early=True`, and the
    model calls already paid for, read from the exception's `run_data.context_wrapper.usage`
    (use 0 if `run_data` is None). Do not let the exception escape: a caller should get a clear
    answer, not a stack trace. Let every other exception propagate.
    """
    raise NotImplementedError
