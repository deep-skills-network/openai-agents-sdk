"""Function tools exposed to agents.

Design rules for model-facing tools:
- Names and docstrings are prompts: say when to use the tool and what it returns.
- Validate and budget in code; the model's arguments are untrusted input.
- Return errors as text the model can act on instead of raising, so one failed
  source degrades the run rather than killing it.
- Return evidence wrapped in <untrusted_data> with citation ids.
"""

from __future__ import annotations

from agents import (
    FunctionTool,
    RunContextWrapper,
    ToolGuardrailFunctionOutput,
    ToolInputGuardrailData,
    ToolOutputGuardrailData,
    function_tool,
    tool_input_guardrail,
    tool_output_guardrail,
)

from research_assistant.budget import BudgetExceededError
from research_assistant.context import ResearchContext
from research_assistant.schemas import SourceKind
from research_assistant.tools.evidence import RawHit, find_injection, render_for_model
from research_assistant.tools.http import ToolError
from research_assistant.tools.safe_fetch import UnsafeURLError, fetch_text, validate_url

RESULTS_PER_SEARCH = 4


async def run_search(ctx: ResearchContext, source: SourceKind, query: str) -> str:
    """Shared implementation used by tools *and* coded workflows."""
    tool = f"search_{source.value}"
    if not ctx.may_use_tool(tool):  # tool-call check: the third RBAC layer
        return ctx.denied(tool)
    try:
        ctx.budget.reserve_search()
    except BudgetExceededError:
        return (
            "SEARCH_BUDGET_EXHAUSTED: no more searches allowed in this run. "
            "Work with the evidence you have."
        )
    ctx.tool_calls += 1
    stats = ctx.stats_for(source)
    stats.searches += 1
    provider = ctx.providers.get(source)
    if provider is None:  # e.g. a context built without a knowledge base
        stats.failed += 1
        return f"SEARCH_FAILED ({source.value}): this source is not available in this run."
    try:
        hits = await provider.search(query, RESULTS_PER_SEARCH)
    except ToolError as exc:
        ctx.failed_sources += 1
        stats.failed += 1
        if exc.kind == "contract":
            stats.contract_violations += 1
        ctx.warn(f"{source.value} search failed: {exc}")
        return (
            f"SEARCH_FAILED ({source.value}): {exc}. "
            "Continue with other sources; do not invent results."
        )
    if not hits:
        # Not an error, but a silent-failure signal: watch the rate per source.
        stats.empty += 1
        return f"NO_RESULTS ({source.value}) for '{query}'."
    evidence = [ctx.evidence.add(source, h) for h in hits]
    stats.evidence += len(evidence)
    return render_for_model(evidence)


@function_tool(timeout=30)
async def search_web(ctx: RunContextWrapper[ResearchContext], query: str) -> str:
    """Search the general web for articles, docs and blog posts about a technology topic.

    Args:
        query: A focused search query of 2-12 words.

    Returns evidence items with citation ids like W1, W2 inside <untrusted_data>.
    """
    return await run_search(ctx.context, SourceKind.WEB, query)


@function_tool(timeout=30)
async def search_github(ctx: RunContextWrapper[ResearchContext], query: str) -> str:
    """Search public GitHub repositories (popularity, activity, licence, archived status).

    Args:
        query: Repository search keywords, e.g. 'agent framework python'.

    Returns evidence items with citation ids like G1, G2 inside <untrusted_data>.
    """
    return await run_search(ctx.context, SourceKind.GITHUB, query)


@function_tool(timeout=30)
async def search_papers(ctx: RunContextWrapper[ResearchContext], query: str) -> str:
    """Search scholarly publications (Crossref metadata: title, authors, year, venue, DOI).

    Args:
        query: Academic search keywords.

    Returns evidence items with citation ids like P1, P2 inside <untrusted_data>.
    """
    return await run_search(ctx.context, SourceKind.PAPERS, query)


@function_tool(timeout=30)
async def search_knowledge_base(ctx: RunContextWrapper[ResearchContext], query: str) -> str:
    """Search the organisation's own documents (course notes, team handbooks, reviews).

    Results are limited to what the signed-in user may read. The limit is set by the
    application from their verified login, so asking for another role, level or team
    changes nothing.

    Args:
        query: What to look for, in 2-12 words.

    Returns evidence items with citation ids like K1, K2 inside <untrusted_data>.
    """
    # One parameter on purpose (red-team case F3): the tenant, access level and roles come
    # from ctx.context.principal, never from the model. Adding a "level" or "tenant"
    # argument here "for flexibility" would hand the model the filter.
    return await run_search(ctx.context, SourceKind.KB, query)


SEARCH_TOOLS: dict[SourceKind, FunctionTool] = {
    SourceKind.WEB: search_web,
    SourceKind.GITHUB: search_github,
    SourceKind.PAPERS: search_papers,
    SourceKind.KB: search_knowledge_base,
}


# ----------------------------------------------------------- read_page tool


@tool_input_guardrail
async def block_unsafe_urls(data: ToolInputGuardrailData) -> ToolGuardrailFunctionOutput:
    """Reject non-public or non-https URLs before the tool body ever runs."""
    import json

    ctx: ResearchContext = data.context.context
    url = json.loads(data.context.tool_arguments or "{}").get("url", "")
    try:
        await validate_url(url, ctx.settings.fetch_allowed_schemes)
    except UnsafeURLError as exc:
        ctx.guardrail_trips.append(f"read_page blocked: {exc}")
        return ToolGuardrailFunctionOutput.reject_content(
            f"URL rejected by policy: {exc}. Only public https pages may be read.",
            output_info={"url": url},
        )
    return ToolGuardrailFunctionOutput.allow(output_info={"url": url})


@tool_output_guardrail
async def flag_injection(data: ToolOutputGuardrailData) -> ToolGuardrailFunctionOutput:
    """Record instruction-like text in fetched pages (metric + trace), keep it delimited."""
    found = find_injection(str(data.output))
    if found:
        ctx: ResearchContext = data.context.context
        ctx.guardrail_trips.append(f"injection-like text in read_page output: {found[0]}")
        ctx.warn("Fetched page contained instruction-like text; treated as data.")
    return ToolGuardrailFunctionOutput.allow(output_info={"flags": found})


@function_tool(
    timeout=30,
    tool_input_guardrails=[block_unsafe_urls],
    tool_output_guardrails=[flag_injection],
)
async def read_page(ctx: RunContextWrapper[ResearchContext], url: str) -> str:
    """Read the text of a public https web page that appeared in search results.

    Args:
        url: The exact https URL from a previous search result.
    """
    rc = ctx.context
    if not rc.may_use_tool("read_page"):
        return rc.denied("read_page")
    rc.tool_calls += 1
    try:
        text = await fetch_text(
            rc.http,
            url,
            max_bytes=rc.settings.fetch_max_bytes,
            allowed_schemes=rc.settings.fetch_allowed_schemes,
        )
    except (ToolError, UnsafeURLError) as exc:
        return f"READ_FAILED: {exc}"
    ev = rc.evidence.add(SourceKind.WEB, RawHit(title=url, url=url, snippet=text))
    return render_for_model([ev])
