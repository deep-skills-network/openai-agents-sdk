"""Human approval + idempotent delivery, and the HTTP API."""

from __future__ import annotations

import json

import httpx
import pytest
from agents import Agent, Runner
from fastapi.testclient import TestClient

from research_assistant.budget import RunBudget
from research_assistant.context import ResearchContext
from research_assistant.llm.providers import ModelFactory
from research_assistant.llm.scripted import ScriptedModel, _call, _msg
from research_assistant.tools.delivery import deliver, deliver_report
from research_assistant.tools.sources import build_providers


class DeliveryModel(ScriptedModel):
    """Scripted: call deliver_report once, then confirm."""

    def _respond(self, system, text, outputs, tools):  # type: ignore[no-untyped-def]
        if not outputs:
            return [_call("deliver_report", {"subject": "Brief", "markdown_body": "# Report"}, 1)]
        return [_msg(f"done: {outputs[-1][1]}")]


@pytest.fixture
async def ctx(settings):
    async with httpx.AsyncClient() as http:
        yield ResearchContext(
            settings=settings,
            models=ModelFactory(settings),
            providers=build_providers(settings, http),
            http=http,
            budget=RunBudget(5, 1, 1.0, 60, "scripted"),
        )


async def test_delivery_requires_approval_and_is_idempotent(ctx: ResearchContext, tmp_path) -> None:
    agent = Agent(name="Deliverer", model=DeliveryModel("writer"), tools=[deliver_report])
    first = await Runner.run(agent, "deliver it", context=ctx)
    assert first.interruptions, "run must pause for human approval"
    assert not list((tmp_path / "outbox").glob("*.md")) if (tmp_path / "outbox").exists() else True

    state = first.to_state()
    state.approve(first.interruptions[0])
    resumed = await Runner.run(agent, state, context=ctx)
    assert "DELIVERED" in resumed.final_output

    again = await deliver(ctx, "Brief", "# Report")  # simulated retry
    assert again.startswith("ALREADY_DELIVERED")
    assert len(list((tmp_path / "outbox").glob("*.md"))) == 1


async def test_rejected_delivery_sends_nothing(ctx: ResearchContext, tmp_path) -> None:
    agent = Agent(name="Deliverer", model=DeliveryModel("writer"), tools=[deliver_report])
    first = await Runner.run(agent, "deliver it", context=ctx)
    state = first.to_state()
    state.reject(first.interruptions[0])
    await Runner.run(agent, state, context=ctx)
    assert not (tmp_path / "outbox").exists() or not list((tmp_path / "outbox").glob("*.md"))


# --------------------------------------------------------------------- API


@pytest.fixture
def client(settings, monkeypatch):
    import research_assistant.api as api

    monkeypatch.setattr(api, "get_settings", lambda: settings)
    with TestClient(api.app) as c:
        yield c


def _events(text: str) -> list[dict]:
    return [json.loads(line[6:]) for line in text.splitlines() if line.startswith("data: ")]


def test_health_and_workflows(client: TestClient) -> None:
    h = client.get("/api/health").json()
    assert h["status"] == "ok" and h["offline"] is True and "api_key" not in json.dumps(h).lower()
    assert {w["name"] for w in client.get("/api/workflows").json()} >= {"chain", "evaluator"}


def test_research_streams_sse(client: TestClient) -> None:
    r = client.post(
        "/api/research",
        json={"query": "Compare agent frameworks for production", "workflow": "chain"},
    )
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/event-stream")
    events = _events(r.text)
    assert events[0]["type"] == "status" and events[-1]["type"] == "result"
    run_id = events[-1]["outcome"]["metrics"]["run_id"]
    assert client.get(f"/api/runs/{run_id}").json()["status"] == "succeeded"


def test_validation_errors(client: TestClient) -> None:
    assert client.post("/api/research", json={"query": "short"}).status_code == 422
    assert (
        client.post(
            "/api/research", json={"query": "valid query text", "workflow": "x"}
        ).status_code
        == 422
    )


def test_access_token_and_rate_limit(settings, monkeypatch) -> None:
    from pydantic import SecretStr

    import research_assistant.api as api

    settings.access_token = SecretStr("s3cret")
    settings.rate_limit_per_minute = 1
    monkeypatch.setattr(api, "get_settings", lambda: settings)
    body = {"query": "Compare agent frameworks for production", "workflow": "chain"}
    with TestClient(api.app) as c:
        assert c.post("/api/research", json=body).status_code == 401
        assert (
            c.post(
                "/api/research", json=body, headers={"Authorization": "Bearer wrong"}
            ).status_code
            == 401
        )
        ok = {"Authorization": "Bearer s3cret"}
        assert c.post("/api/research", json=body, headers=ok).status_code == 200
        assert c.post("/api/research", json=body, headers=ok).status_code == 429


def test_security_headers(client: TestClient) -> None:
    r = client.get("/api/health")
    assert r.headers["x-content-type-options"] == "nosniff"
