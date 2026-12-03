"""Guardrails: deterministic first, SDK-native where it helps, LLM review last.

Three layers, cheapest first:
1. Deterministic checks in plain Python (`screen_query`, `citation_problems`).
2. The same checks wired into SDK guardrails, so they run inside the agent
   loop and show up in traces (`query_guardrail`, `citation_guardrail`).
3. An LLM evaluator for things code cannot judge (see workflows/evaluator_optimizer).

An LLM judge is never a substitute for authorisation, input validation or
least-privilege tools.
"""

from __future__ import annotations

import re
from typing import Any

from agents import (
    Agent,
    GuardrailFunctionOutput,
    RunContextWrapper,
    input_guardrail,
    output_guardrail,
)

from research_assistant.schemas import Report
from research_assistant.tools.evidence import find_injection

CITE_RE = re.compile(r"\[([A-Z]\d+)\]")
SECRET_RE = re.compile(r"(sk-[A-Za-z0-9_\-]{16,}|tvly-[A-Za-z0-9]{16,}|gh[pousr]_[A-Za-z0-9]{20,})")
MAX_QUERY_CHARS = 500


def screen_query(query: str) -> str | None:
    """Return a rejection reason, or None if the query may proceed."""
    if len(query) > MAX_QUERY_CHARS:
        return "Query too long."
    if SECRET_RE.search(query):
        return "Query appears to contain a credential; remove it and try again."
    if find_injection(query):
        return "Query contains instruction-override text."
    return None


def citation_problems(report: Report, known_ids: set[str]) -> list[str]:
    """Deterministic grounding checks on a report."""
    problems: list[str] = []
    inline = {m for s in report.sections for m in CITE_RE.findall(s.body)}
    declared = set(report.cited_ids)
    if unknown := sorted((inline | declared) - known_ids):
        problems.append(f"unknown citation ids: {', '.join(unknown)}")
    if missing := sorted(inline - declared):
        problems.append(f"cited inline but not declared: {', '.join(missing)}")
    if known_ids and not inline:
        problems.append("no inline citations although evidence exists")
    if not report.limitations.strip():
        problems.append("limitations section is empty")
    return problems


@input_guardrail
async def query_guardrail(
    ctx: RunContextWrapper[Any],
    agent: Agent[Any],
    input: Any,
) -> GuardrailFunctionOutput:
    text = input if isinstance(input, str) else str(input[-1]) if input else ""
    reason = screen_query(text)
    return GuardrailFunctionOutput(output_info={"reason": reason}, tripwire_triggered=bool(reason))


@output_guardrail
async def citation_guardrail(
    ctx: RunContextWrapper[Any], agent: Agent[Any], output: Report
) -> GuardrailFunctionOutput:
    known = set(ctx.context.evidence.items) if hasattr(ctx.context, "evidence") else set()
    problems = citation_problems(output, known)
    return GuardrailFunctionOutput(
        output_info={"problems": problems},
        tripwire_triggered=any(p.startswith("unknown citation") for p in problems),
    )
