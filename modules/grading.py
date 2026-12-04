"""Helpers for module autograder checks.

- `load(__file__, "exercise_m01")` imports the learner's exercise file next to the check.
  If RA_SOLUTIONS_DIR is set (instructors only), the matching `<name>_solution.py`
  from that directory is used instead, so CI can validate the checks themselves.
- `attempt(...)` / `attempt_async(...)` turn an unimplemented exercise into a skip,
  so a fresh clone is green and you see "skipped" until you try.
- `scripted_settings()` gives SDK exercises a deterministic, keyless environment: the
  scripted test double plus fixture search, whatever your `.env` says.
"""

from __future__ import annotations

import importlib.util
import os
import sys
from collections.abc import Awaitable, Callable
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest


def load(check_file: str, name: str) -> ModuleType:
    here = Path(check_file).resolve().parent
    path = here / f"{name}.py"
    solutions = os.getenv("RA_SOLUTIONS_DIR")
    if solutions:
        candidate = Path(solutions) / here.name / f"{name}_solution.py"
        if candidate.exists():
            path = candidate
    spec = importlib.util.spec_from_file_location(f"{here.name.replace('-', '_')}_{name}", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dataclasses and pickling look modules up by name
    spec.loader.exec_module(module)
    return module


def attempt(fn: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
    try:
        return fn(*args, **kwargs)
    except NotImplementedError:
        pytest.skip("exercise not attempted yet")


async def attempt_async(fn: Callable[..., Awaitable[Any]], *args: Any, **kwargs: Any) -> Any:
    try:
        return await fn(*args, **kwargs)
    except NotImplementedError:
        pytest.skip("exercise not attempted yet")


def scripted_settings(**overrides: Any) -> Any:
    """Settings for grading SDK exercises: scripted model, fixture search, no `.env`."""
    from research_assistant.config import ModelProvider, SearchBackend, Settings

    return Settings(
        model_provider=ModelProvider.SCRIPTED,
        search_backend=SearchBackend.FIXTURE,
        tracing_enabled=False,
        _env_file=None,  # type: ignore[call-arg]
        **overrides,
    )
