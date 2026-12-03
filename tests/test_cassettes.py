"""Record/replay of runs (cassettes). The scripted model stands in for a live one here;
the mechanism is identical for OpenAI or Ollama recordings."""

from __future__ import annotations

import json

import pytest

from research_assistant.config import ModelProvider, SearchBackend, Settings
from research_assistant.llm.cassette import model_key, reset_registry
from research_assistant.schemas import ResearchRequest
from research_assistant.service import ResearchService
from research_assistant.workflows import WORKFLOWS
from tests.conftest import COMPARATIVE_QUERY

CASES = [
    (COMPARATIVE_QUERY, None),
    ("Survey of research on evaluating LLM agents", "papers:timeout"),
    ("Compare agent frameworks for production use", "web:inject"),
    ("Give me a recipe for banana bread", None),
]


def _settings(tmp_path, **kw) -> Settings:
    return Settings(
        search_backend=SearchBackend.FIXTURE,
        data_dir=str(tmp_path / "data"),
        tracing_enabled=False,
        _env_file=None,  # type: ignore[call-arg]
        **kw,
    )


@pytest.fixture(autouse=True)
def _fresh_registry():
    reset_registry()
    yield
    reset_registry()


def _fingerprint(outcome) -> tuple:
    return (
        outcome.status,
        outcome.report.model_dump_json() if outcome.report else None,
        [e.id for e in outcome.evidence],
        outcome.metrics.requests,
        outcome.metrics.input_tokens,
        outcome.metrics.output_tokens,
    )


@pytest.mark.parametrize("workflow", sorted(WORKFLOWS))
async def test_record_then_replay_is_identical(tmp_path, workflow: str) -> None:
    path = str(tmp_path / f"{workflow}.json")
    rec = _settings(
        tmp_path, model_provider=ModelProvider.SCRIPTED, cassette=path, cassette_record=True
    )
    recorded = []
    for query, faults in CASES:
        o = await ResearchService(rec, faults=faults, persist=False).run(
            ResearchRequest(query=query, workflow=workflow)
        )
        recorded.append(_fingerprint(o))

    reset_registry()
    rep = _settings(tmp_path, model_provider=ModelProvider.REPLAY, cassette=path)
    for (query, faults), expected in zip(CASES, recorded, strict=True):
        o = await ResearchService(rep, faults=faults, persist=False).run(
            ResearchRequest(query=query, workflow=workflow)
        )
        assert _fingerprint(o) == expected
        assert o.metrics.model == "replay:scripted"

    data = json.loads((tmp_path / f"{workflow}.json").read_text())
    assert data["meta"]["model"] == "scripted" and data["model"]


async def test_replay_miss_fails_loudly(tmp_path) -> None:
    path = str(tmp_path / "c.json")
    rec = _settings(
        tmp_path, model_provider=ModelProvider.SCRIPTED, cassette=path, cassette_record=True
    )
    await ResearchService(rec, persist=False).run(
        ResearchRequest(query=COMPARATIVE_QUERY, workflow="chain")
    )
    reset_registry()
    rep = _settings(tmp_path, model_provider=ModelProvider.REPLAY, cassette=path)
    o = await ResearchService(rep, persist=False).run(
        ResearchRequest(query="A question that was never recorded at all", workflow="chain")
    )
    assert o.status == "failed"
    assert "re-record" in o.message


def test_key_ignores_volatile_fields() -> None:
    a = [{"type": "message", "id": "msg_1", "status": "completed", "content": "x"}]
    b = [{"type": "message", "id": "msg_2", "status": "in_progress", "content": "x"}]
    c = [{"type": "message", "id": "msg_1", "content": "y"}]
    assert model_key("writer", "s", a, [], None) == model_key("writer", "s", b, [], None)
    assert model_key("writer", "s", a, [], None) != model_key("writer", "s", c, [], None)
    assert model_key("writer", "s", a, [], None) != model_key("planner", "s", a, [], None)


def test_config_validation(tmp_path) -> None:
    with pytest.raises(ValueError, match="RA_CASSETTE"):
        _settings(tmp_path, model_provider=ModelProvider.REPLAY)
    with pytest.raises(ValueError, match="RA_CASSETTE"):
        _settings(tmp_path, cassette_record=True)
    s = _settings(tmp_path, model_provider=ModelProvider.REPLAY, cassette="x.json")
    assert s.effective_concurrency == 1 and s.uses_cassette


def test_replay_prices_as_recorded_model() -> None:
    from research_assistant.pricing import estimate_cost_usd

    assert estimate_cost_usd("replay:gpt-6-luna", 1_000_000, 0) == pytest.approx(0.10)
