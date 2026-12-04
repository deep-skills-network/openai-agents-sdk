"""The scripted test double supports the handoff demo in M03 (triage → specialist desks)."""

from __future__ import annotations

from agents import Agent, Runner

from research_assistant.config import ModelProvider, SearchBackend, Settings
from research_assistant.llm.providers import ModelFactory


def _desks():
    models = ModelFactory(
        Settings(
            model_provider=ModelProvider.SCRIPTED,
            search_backend=SearchBackend.FIXTURE,
            _env_file=None,  # type: ignore[call-arg]
        )
    )
    billing = Agent(name="Billing Desk", model=models.for_role("specialist"))
    technical = Agent(name="Technical Desk", model=models.for_role("specialist"))
    return Agent(name="Triage", model=models.for_role("triage"), handoffs=[billing, technical])


async def test_triage_hands_off_by_topic_and_control_does_not_return() -> None:
    triage = _desks()
    billing = await Runner.run(triage, "I was charged twice on my invoice")
    technical = await Runner.run(triage, "The API returns HTTP 500")
    assert billing.last_agent.name == "Billing Desk"
    assert technical.last_agent.name == "Technical Desk"
    assert [i.type for i in billing.new_items] == [
        "handoff_call_item",
        "handoff_output_item",
        "message_output_item",
    ]
    assert billing.context_wrapper.usage.requests == 2  # triage once, then the desk answers
