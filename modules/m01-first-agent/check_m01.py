from __future__ import annotations

import pytest
from agents import FunctionTool
from grading import attempt, load

pytestmark = pytest.mark.module
ex = load(__file__, "exercise_m01")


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


@pytest.mark.parametrize(
    ("profile", "expected"),
    [
        (P(rules_suffice=True), "rules"),
        (P(needs_language_understanding=False), "classical_ml"),
        (P(single_call_suffices=True), "single_llm_call"),
        (P(), "workflow"),
        (P(steps_known_in_advance=False), "agent"),
        # cheapest adequate wins even when later flags are set
        (P(rules_suffice=True, steps_known_in_advance=False), "rules"),
    ],
)
def test_ladder(profile, expected: str) -> None:
    assert attempt(ex.choose_solution, profile) == expected


def test_ladder_approval() -> None:
    assert attempt(ex.needs_human_approval, P(external_side_effects=True, error_cost="high"))
    assert not attempt(ex.needs_human_approval, P(external_side_effects=True, error_cost="low"))
    assert not attempt(ex.needs_human_approval, P(external_side_effects=False, error_cost="high"))


def test_reading_time() -> None:
    assert attempt(ex.reading_time_minutes, "word " * 230) == 1
    assert attempt(ex.reading_time_minutes, "word " * 231) == 2
    assert attempt(ex.reading_time_minutes, "") == 1
    assert attempt(ex.reading_time_minutes, "word " * 100, words_per_minute=50) == 2
    with pytest.raises(ValueError):
        attempt(ex.reading_time_minutes, "x", words_per_minute=0)


def test_tool_schema() -> None:
    tool = ex.estimate_reading_time
    if tool is None:
        pytest.skip("exercise not attempted yet")
    assert isinstance(tool, FunctionTool)
    assert tool.name == "estimate_reading_time"
    schema = tool.params_json_schema
    assert "text" in schema["properties"]
    assert "words_per_minute" in schema["properties"]
    assert "text" in schema.get("required", [])
    assert len(tool.description) > 20, "the description is a prompt: say when to use it"
