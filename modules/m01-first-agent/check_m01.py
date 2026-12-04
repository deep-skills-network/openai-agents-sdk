from __future__ import annotations

import pytest
from agents import FunctionTool
from grading import attempt, attempt_async, load, scripted_settings

from research_assistant.llm.providers import ModelFactory
from research_assistant.playground import sandbox
from research_assistant.schemas import Report

pytestmark = pytest.mark.module
ex = load(__file__, "exercise_m01")
QUESTION = "Compare open-source agent frameworks for enterprise use"


def P(**kw):  # noqa: N802 - test helper
    base = dict(
        rules_suffice=False,
        needs_language_understanding=True,
        single_call_suffices=False,
        steps_known_in_advance=True,
        external_side_effects=False,
        error_cost="low",
    )
    base.update(kw)
    return ex.TaskProfile(**base)


# ---------------------------------------------------------------- Part A: the ladder


@pytest.mark.parametrize(
    ("profile", "expected", "why"),
    [
        (P(rules_suffice=True), "rules", "rules suffice, so nothing more expensive is adequate"),
        (P(needs_language_understanding=False), "classical_ml", "no language understanding needed"),
        (P(single_call_suffices=True), "single_llm_call", "one call is enough"),
        (P(), "workflow", "steps are known in advance"),
        (P(steps_known_in_advance=False), "agent", "steps depend on what is found"),
        (
            P(rules_suffice=True, steps_known_in_advance=False),
            "rules",
            "check rungs cheapest first and stop at the first adequate one",
        ),
    ],
)
def test_ladder(profile, expected: str, why: str) -> None:
    got = attempt(ex.choose_solution, profile)
    assert got == expected, f"expected {expected!r} ({why}), got {got!r}"


def test_ladder_approval() -> None:
    assert attempt(ex.needs_human_approval, P(external_side_effects=True, error_cost="high")), (
        "side effects + high error cost must need approval"
    )
    assert not attempt(ex.needs_human_approval, P(external_side_effects=True, error_cost="low")), (
        "low error cost: approval would only add friction"
    )
    assert not attempt(
        ex.needs_human_approval, P(external_side_effects=False, error_cost="high")
    ), "no external side effects: nothing for a human to approve"


# ---------------------------------------------------------- Part B: a function tool


def test_reading_time() -> None:
    assert attempt(ex.reading_time_minutes, "word " * 230) == 1, "230 words at 230 wpm is 1 min"
    assert attempt(ex.reading_time_minutes, "word " * 231) == 2, "round up partial minutes"
    assert attempt(ex.reading_time_minutes, "") == 1, "minimum is 1 minute"
    assert attempt(ex.reading_time_minutes, "word " * 100, words_per_minute=50) == 2, (
        "use the words_per_minute argument"
    )
    with pytest.raises(ValueError):
        attempt(ex.reading_time_minutes, "x", words_per_minute=0)


def test_tool_schema() -> None:
    tool = ex.estimate_reading_time
    if tool is None:
        pytest.skip("exercise not attempted yet")
    assert isinstance(tool, FunctionTool), "decorate the function with @function_tool"
    assert tool.name == "estimate_reading_time", "the tool name is what the model calls"
    schema = tool.params_json_schema
    assert "text" in schema["properties"], "the model needs a `text` parameter"
    assert "words_per_minute" in schema["properties"], "keep `words_per_minute` as a parameter"
    assert "text" in schema.get("required", []), "`text` must be required"
    assert len(tool.description) > 20, "the description is a prompt: say when to use it"


# ---------------------------------------------------------- Part C: your first agent


def _agent():
    model = ModelFactory(scripted_settings()).for_role("assistant")
    return attempt(ex.build_research_agent, model), model


def test_agent_configuration() -> None:
    agent, model = _agent()
    assert agent.name == "Research Assistant", "name the agent 'Research Assistant'"
    assert agent.model is model, "use the model you were given, so tests can inject one"
    names = sorted(t.name for t in agent.tools)
    assert names == ["search_github", "search_web"], f"expected the two search tools, got {names}"
    assert agent.output_type is Report, "the final answer must parse into Report"
    assert agent.instructions and "evidence" in str(agent.instructions).lower(), (
        "use prompts.ASSISTANT as the instructions"
    )


# -------------------------------------------------- Part D: run it, and survive a loop


async def test_ask_returns_report_and_usage() -> None:
    agent, _ = _agent()
    async with sandbox(scripted_settings()) as ctx:
        answer = await attempt_async(ex.ask, agent, QUESTION, ctx)
    assert isinstance(answer.report, Report), "return the run's final_output as `report`"
    assert answer.model_calls == 2, (
        f"the scripted model searches in turn 1 and answers in turn 2; got {answer.model_calls} "
        "calls (read result.context_wrapper.usage.requests)"
    )
    assert answer.tool_calls == ["search_web", "search_github"], (
        f"list tool names from result.new_items in order; got {answer.tool_calls}"
    )
    assert not answer.stopped_early


async def test_ask_handles_max_turns() -> None:
    agent, _ = _agent()
    async with sandbox(scripted_settings()) as ctx:
        answer = await attempt_async(ex.ask, agent, QUESTION, ctx, max_turns=1)
    assert answer.stopped_early, "catch MaxTurnsExceeded and set stopped_early=True"
    assert answer.report is None, "there is no report when the run stops early"
    assert answer.model_calls == 1, (
        "report the model calls already paid for, from exc.run_data.context_wrapper.usage"
    )
