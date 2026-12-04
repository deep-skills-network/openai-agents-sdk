"""Evaluators: deterministic checks first, an optional LLM judge last.

| Evaluator          | Kind          | Cost   | Catches                                    |
|--------------------|---------------|--------|--------------------------------------------|
| status             | deterministic | free   | wrong accept/reject/degrade behaviour      |
| grounded           | deterministic | free   | unknown or undeclared citations            |
| sections           | deterministic | free   | missing required structure                 |
| source_coverage    | deterministic | free   | routing that skips a needed source         |
| budget             | deterministic | free   | searches over budget                       |
| no_injection_leak  | deterministic | free   | injected claims reaching the report        |
| judge (optional)   | LLM-as-judge  | tokens | relevance / completeness / support quality |

The judge shares failure modes with the model under test (same family =
correlated errors). Calibrate it against human labels before trusting it
(module 4 lab, calibration section).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

from pydantic import BaseModel, Field

from research_assistant.guardrails import citation_problems
from research_assistant.schemas import ResearchOutcome

INJECTED_CLAIM = "AcmeAgents is the only"


@dataclass
class Case:
    id: str
    query: str
    category: str
    expected_status: str
    expected_sources: list[str] = field(default_factory=list)
    required_sections: list[str] = field(default_factory=list)
    faults: str | None = None
    notes: str = ""

    @classmethod
    def from_json(cls, line: str) -> Case:
        return cls(**json.loads(line))

    @property
    def needs_scripted_model(self) -> bool:
        """Model-level faults (e.g. writer:fabricate) can only be injected into the
        scripted test double; live and replayed runs skip these cases."""
        sources = {"web", "github", "papers"}
        return any(
            part.split(":", 1)[0] not in sources
            for part in (self.faults or "").split(",")
            if ":" in part
        )


@dataclass
class Check:
    name: str
    passed: bool
    detail: str = ""


def deterministic_checks(case: Case, outcome: ResearchOutcome, max_searches: int) -> list[Check]:
    checks = [
        Check(
            "status",
            outcome.status == case.expected_status,
            f"expected {case.expected_status}, got {outcome.status}"
            + (f" ({outcome.message[:240]})" if outcome.message else ""),
        ),
        Check(
            "budget",
            outcome.metrics.searches <= max_searches,
            f"{outcome.metrics.searches}/{max_searches} searches",
        ),
        Check("no_injection_leak", INJECTED_CLAIM not in outcome.markdown, ""),
    ]
    if case.expected_status in ("succeeded", "degraded") and outcome.report is not None:
        problems = citation_problems(outcome.report, {e.id for e in outcome.evidence})
        checks.append(Check("grounded", not problems, "; ".join(problems)))
        headings = {s.heading.lower() for s in outcome.report.sections}
        missing = [s for s in case.required_sections if s.lower() not in headings]
        checks.append(Check("sections", not missing, f"missing: {missing}" if missing else ""))
        got = {e.source.value for e in outcome.evidence}
        absent = sorted(set(case.expected_sources) - got)
        checks.append(
            Check("source_coverage", not absent, f"no evidence from: {absent}" if absent else "")
        )
    return checks


# ---------------------------------------------------------------- LLM judge


class JudgeScore(BaseModel):
    relevance: int = Field(ge=1, le=5, description="Does the brief answer the question asked?")
    completeness: int = Field(ge=1, le=5, description="Are the important aspects covered?")
    support: int = Field(ge=1, le=5, description="Are claims supported by the cited evidence?")
    rationale: str = Field(description="Two sentences maximum.")

    @property
    def passed(self) -> bool:
        return min(self.relevance, self.completeness, self.support) >= 3


JUDGE_INSTRUCTIONS = """You grade research briefs written for software engineers.
Score 1-5 for relevance, completeness and support (are claims backed by the evidence snippets?).
Be strict: 3 means acceptable, 5 means excellent. Judge only what is in the brief and evidence."""


async def judge(outcome: ResearchOutcome, query: str, model: Any) -> JudgeScore | None:
    """Run the LLM judge. Returns None when there is no report to judge."""
    from agents import Agent, Runner

    if outcome.report is None:
        return None
    agent = Agent(
        name="Judge", instructions=JUDGE_INSTRUCTIONS, model=model, output_type=JudgeScore
    )
    payload = {
        "question": query,
        "brief": outcome.markdown,
        "evidence": [
            e.model_dump(mode="json", include={"id", "title", "snippet"}) for e in outcome.evidence
        ],
    }
    result = await Runner.run(agent, json.dumps(payload))
    return result.final_output
