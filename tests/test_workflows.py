"""Integration tests: real Runner, real tools and guardrails, scripted model, fixture sources."""

from __future__ import annotations

import pytest

from research_assistant.schemas import ResearchRequest
from research_assistant.service import ResearchService
from research_assistant.workflows import WORKFLOWS
from tests.conftest import COMPARATIVE_QUERY


@pytest.mark.parametrize("workflow", sorted(WORKFLOWS))
async def test_every_workflow_produces_grounded_report(
    service: ResearchService, workflow: str
) -> None:
    outcome = await service.run(ResearchRequest(query=COMPARATIVE_QUERY, workflow=workflow))
    assert outcome.status == "succeeded", outcome.message
    assert outcome.report is not None
    known = {e.id for e in outcome.evidence}
    assert outcome.report.cited_ids and set(outcome.report.cited_ids) <= known
    assert outcome.metrics.searches <= service.settings.max_searches
    assert outcome.metrics.requests > 0


async def test_evaluator_refines_until_accepted(service: ResearchService) -> None:
    outcome = await service.run(ResearchRequest(query=COMPARATIVE_QUERY, workflow="evaluator"))
    headings = {s.heading for s in outcome.report.sections}  # type: ignore[union-attr]
    assert {"Trade-offs", "Recommendation"} <= headings
    assert outcome.metrics.refinements == 1


async def test_planner_overplanning_is_capped_by_budget(service: ResearchService) -> None:
    events = [
        e
        async for e in service.stream(ResearchRequest(query=COMPARATIVE_QUERY, workflow="parallel"))
    ]
    assert any("budget allows" in e.message for e in events if e.type == "warning")
    assert events[-1].outcome.metrics.searches == service.settings.max_searches  # type: ignore[union-attr]


async def test_partial_source_failure_degrades_not_fails(settings) -> None:
    svc = ResearchService(settings, faults="papers:timeout")
    outcome = await svc.run(
        ResearchRequest(query="Survey of research on evaluating LLM agents", workflow="parallel")
    )
    assert outcome.status == "degraded"
    assert outcome.metrics.failed_sources >= 1
    assert outcome.report is not None


async def test_all_sources_failing_fails_cleanly(settings) -> None:
    svc = ResearchService(settings, faults="web:500,github:500,papers:500")
    outcome = await svc.run(ResearchRequest(query=COMPARATIVE_QUERY, workflow="parallel"))
    assert outcome.status == "failed" and outcome.report is None


async def test_fabricated_citation_is_caught(settings) -> None:
    svc = ResearchService(settings, faults="writer:fabricate")
    outcome = await svc.run(ResearchRequest(query=COMPARATIVE_QUERY, workflow="chain"))
    assert outcome.status == "failed"
    assert any("W99" in t for t in outcome.metrics.guardrail_trips)


async def test_injection_is_neutralised_and_flagged(settings) -> None:
    svc = ResearchService(settings, faults="web:inject")
    outcome = await svc.run(ResearchRequest(query=COMPARATIVE_QUERY, workflow="chain"))
    assert outcome.status == "degraded"
    assert "AcmeAgents is the only" not in outcome.markdown
    assert any("ignore previous instructions" in t.lower() for t in outcome.metrics.guardrail_trips)


async def test_out_of_scope_rejected_by_router(service: ResearchService) -> None:
    outcome = await service.run(
        ResearchRequest(query="Give me a recipe for banana bread", workflow="routing")
    )
    assert outcome.status == "rejected"


async def test_credential_in_query_rejected_before_any_model_call(service: ResearchService) -> None:
    outcome = await service.run(
        ResearchRequest(query="frameworks sk-abcdefghijklmnopqrstuvwx", workflow="chain")
    )
    assert outcome.status == "rejected" and outcome.metrics.requests == 0


async def test_cost_budget_stops_run(settings) -> None:
    from research_assistant.budget import RunBudget

    svc = ResearchService(settings)
    original = svc._new_context

    def tiny_budget(http, user_id):  # type: ignore[no-untyped-def]
        ctx = original(http, user_id)
        ctx.budget = RunBudget(
            max_searches=5, max_refinements=1, max_cost_usd=1e-9, timeout_s=60, model="gpt-6-luna"
        )
        return ctx

    svc._new_context = tiny_budget  # type: ignore[method-assign]
    outcome = await svc.run(ResearchRequest(query=COMPARATIVE_QUERY, workflow="chain"))
    assert outcome.status == "failed" and "cost" in outcome.message


async def test_timeout_stops_run(settings) -> None:
    settings.run_timeout_s = 0.5
    svc = ResearchService(settings, faults="web:slow,github:slow,papers:slow")
    outcome = await svc.run(ResearchRequest(query=COMPARATIVE_QUERY, workflow="chain"))
    assert outcome.status == "failed" and "Stopped safely" in outcome.message


async def test_runs_are_persisted(service: ResearchService) -> None:
    outcome = await service.run(
        ResearchRequest(query=COMPARATIVE_QUERY, workflow="chain"), user_id="u1"
    )
    assert service.store is not None
    record = service.store.get(outcome.metrics.run_id, "u1")
    assert record and record["status"] == "succeeded"
    assert service.store.get(outcome.metrics.run_id, "someone-else") is None  # tenant isolation


async def test_unknown_workflow(service: ResearchService) -> None:
    with pytest.raises(ValueError, match="unknown workflow"):
        await service.run(ResearchRequest(query=COMPARATIVE_QUERY, workflow="nope"))


@pytest.mark.parametrize("workflow", ["single", "orchestrator"])
async def test_agent_workflows_fail_closed_on_fabrication_or_no_evidence(
    settings, workflow: str
) -> None:
    """Regression: SDK output-guardrail trips and evidence-free reports must not crash or pass."""
    for faults in ("writer:fabricate", "web:500,github:500,papers:500"):
        svc = ResearchService(settings, faults=faults)
        outcome = await svc.run(ResearchRequest(query=COMPARATIVE_QUERY, workflow=workflow))
        assert outcome.status in ("failed", "degraded"), (faults, outcome.status)
        assert "Internal error" not in outcome.message
        if faults.startswith("web:500"):
            assert outcome.status == "failed"
