"""Agent definitions: one factory per role.

Agents are cheap, declarative objects. Building them through factories that
take a `ModelFactory` keeps them free of global state and lets tests inject a
scripted model. (The module is called `team` to avoid clashing with the SDK's
`agents` package.)
"""

from __future__ import annotations

import json
from typing import Any

from agents import (
    Agent,
    ModelSettings,
    RunContextWrapper,
    RunResult,
    RunResultStreaming,
    function_tool,
)

from research_assistant import prompts
from research_assistant.guardrails import citation_guardrail, query_guardrail
from research_assistant.llm.providers import ModelFactory
from research_assistant.schemas import (
    Critique,
    Finding,
    Report,
    ResearchPlan,
    RouteDecision,
    SourceKind,
)
from research_assistant.tools.evidence import render_for_model
from research_assistant.tools.function_tools import SEARCH_TOOLS

REQUIRED = ModelSettings(tool_choice="required")


def router(models: ModelFactory) -> Agent[Any]:
    return Agent(
        name="Router",
        instructions=prompts.ROUTER,
        model=models.for_role("router"),
        output_type=RouteDecision,
    )


def planner(models: ModelFactory) -> Agent[Any]:
    return Agent(
        name="Planner",
        instructions=prompts.PLANNER,
        model=models.for_role("planner"),
        output_type=ResearchPlan,
    )


def researcher(models: ModelFactory, source: SourceKind) -> Agent[Any]:
    return Agent(
        name=f"{source.value.title()} Researcher",
        instructions=prompts.RESEARCHER,
        model=models.for_role("researcher"),
        tools=[SEARCH_TOOLS[source]],
        model_settings=REQUIRED,
        reset_tool_choice=True,  # after the forced call, let the model answer (no tool loop)
        output_type=Finding,
    )


def writer(models: ModelFactory, *, instructions: str = prompts.WRITER) -> Agent[Any]:
    return Agent(
        name="Writer",
        instructions=instructions,
        model=models.for_role("writer"),
        output_type=Report,
        output_guardrails=[citation_guardrail],
    )


def evaluator(models: ModelFactory) -> Agent[Any]:
    return Agent(
        name="Evaluator",
        instructions=prompts.EVALUATOR,
        model=models.for_role("evaluator"),
        output_type=Critique,
    )


def assistant(models: ModelFactory) -> Agent[Any]:
    """Augmented LLM: one agent, search tools, structured output."""
    return Agent(
        name="Research Assistant",
        instructions=prompts.ASSISTANT,
        model=models.for_role("assistant"),
        tools=list(SEARCH_TOOLS.values()),
        output_type=Report,
        input_guardrails=[query_guardrail],
        output_guardrails=[citation_guardrail],
    )


def writer_input(
    query: str, findings: list[Finding], ctx: Any, feedback: list[str] | None = None
) -> str:
    """Build the writer's input: question, findings and delimited evidence."""
    evidence = ctx.evidence.all()
    payload = {
        "query": query,
        "findings": [f.model_dump() for f in findings],
        "evidence": [
            e.model_dump(mode="json", include={"id", "title", "url", "snippet"}) for e in evidence
        ],
        "feedback": feedback or [],
    }
    return json.dumps(payload) + "\n\n" + render_for_model(evidence)


async def _finding_text(result: RunResult | RunResultStreaming) -> str:
    return result.final_output.model_dump_json()  # type: ignore[union-attr]


def manager(models: ModelFactory) -> Agent[Any]:
    """Orchestrator-workers: the manager decides which specialists to call."""
    research_tools = [
        researcher(models, s).as_tool(
            tool_name=f"research_{s.value}",
            tool_description=f"Research one task using {s.value} sources. Input: JSON "
            '{"task": {"source": "' + s.value + '", "query": "..."}}',
            custom_output_extractor=_finding_text,
        )
        for s in SourceKind
    ]

    @function_tool
    async def write_report(ctx: RunContextWrapper[Any], query: str) -> str:
        """Write the final research brief from all evidence gathered so far.

        Args:
            query: The user's original research question.
        """
        rc = ctx.context
        result = await rc.run_agent(writer(models), writer_input(query, [], rc))
        return result.final_output.model_dump_json()

    return Agent(
        name="Research Manager",
        instructions=prompts.MANAGER,
        model=models.for_role("manager"),
        tools=[*research_tools, write_report],
        output_type=Report,
        input_guardrails=[query_guardrail],
    )
