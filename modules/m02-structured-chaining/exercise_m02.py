"""M02 exercise: business rules in schemas, budgets in code."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel

from research_assistant.schemas import SearchTask, SourceKind


class Recommendation(BaseModel):
    """A decision-ready recommendation.

    Rules:
    - `options`: at least two distinct option names
    - `chosen`: must be exactly one of `options`
    - `confidence`: one of "low", "medium", "high"
    - `rationale`: at least 20 characters
    """

    options: list[str]
    chosen: str
    confidence: str
    rationale: str

    # TODO: add Field constraints, a Literal type and a model_validator(mode="after")
    def __init__(self, **data: Any) -> None:
        raise NotImplementedError


def enforce_plan(
    tasks: list[SearchTask], *, allowed_sources: set[SourceKind], max_tasks: int
) -> list[SearchTask]:
    """Apply policy and budget to a model-proposed plan, in code.

    - drop tasks whose source is not allowed
    - drop tasks whose query duplicates an earlier one (ignore case and extra whitespace)
    - keep the original order
    - return at most `max_tasks` tasks (0 → empty list)
    """
    raise NotImplementedError
