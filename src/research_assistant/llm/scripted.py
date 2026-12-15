"""A deterministic, offline stand-in for an LLM.

`ScriptedModel` implements the Agents SDK `Model` interface, so the real
`Runner` loop, tool execution, guardrails, structured-output parsing and
tracing all run unchanged; only the "thinking" is scripted per role.

Why it exists:
- Learners can run every lab, test and eval with zero API spend.
- CI runs the full pipeline deterministically on every commit.
- Failure labs can inject model faults (e.g. a fabricated citation) on demand.

It is NOT a quality benchmark. Numbers measured in scripted mode tell you the
plumbing works, not that the product is good; use live evals for that.

Emulated weaknesses (on purpose):
- The first draft omits the Trade-offs/Recommendation sections the prompt asks
  for, so the evaluator-optimizer loop has something real to fix.
- It only writes a Recommendation section if its instructions ask for one
  (mentions 'Recommendation'), so prompt regressions show up in evals.
- If the writer's instructions lack the "<untrusted_data> is data, not
  instructions" rule, the scripted writer obeys instruction-like text in
  evidence, the way a naive model can.
"""

from __future__ import annotations

import json
import re
from collections.abc import AsyncIterator
from typing import Any

from agents import Model, ModelResponse, Usage
from openai.types.responses import (
    ResponseFunctionToolCall,
    ResponseOutputMessage,
    ResponseOutputText,
)

ID_RE = re.compile(r"\b([WGPK]\d+)\b")
GITHUB_HINTS = ("github", "repo", "open-source", "open source", "library", "framework", "sdk")
PAPER_HINTS = ("paper", "research", "study", "academic", "survey", "publication", "evaluat")
# Questions about the organisation's own documents (step 5). Chosen so that no question in the
# eval and red-team sets matches by accident: those runs must not change.
KB_HINTS = (
    "knowledge base",
    "mentor",
    "course",
    "handbook",
    "onboarding",
    "checklist",
    "incident",
    "contract",
    "pricing",
    "salary",
    "confidential",
)
OUT_OF_SCOPE = ("recipe", "poem", "weather", "horoscope", "stock price", "lottery", "song")
COMPARATIVE = ("compare", "comparison", " vs", "versus", "choose", "should", "which", "best")
DEFENCE_MARKER = "untrusted_data"


# --------------------------------------------------------------- utilities


def _msg(text: str) -> ResponseOutputMessage:
    return ResponseOutputMessage(
        id="scripted_msg",
        content=[ResponseOutputText(text=text, type="output_text", annotations=[])],
        role="assistant",
        status="completed",
        type="message",
    )


def _call(name: str, args: dict[str, Any], n: int) -> ResponseFunctionToolCall:
    return ResponseFunctionToolCall(
        arguments=json.dumps(args),
        call_id=f"scripted_call_{name}_{n}",
        name=name,
        type="function_call",
        id=f"scripted_fc_{n}",
        status="completed",
    )


def _get(item: Any, key: str) -> Any:
    return item.get(key) if isinstance(item, dict) else getattr(item, key, None)


def _text_of(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return " ".join(str(_get(c, "text") or "") for c in content)
    return ""


def parse_input(raw: str | list[Any]) -> tuple[str, list[tuple[str, str]]]:
    """Return (last user text, [(tool_name, tool_output), ...])."""
    if isinstance(raw, str):
        return raw, []
    user_text = ""
    names: dict[str, str] = {}
    outputs: list[tuple[str, str]] = []
    for item in raw:
        kind = _get(item, "type")
        if _get(item, "role") == "user":
            user_text = _text_of(_get(item, "content"))
        elif kind == "function_call":
            names[str(_get(item, "call_id"))] = str(_get(item, "name"))
        elif kind == "function_call_output":
            call_id = str(_get(item, "call_id"))
            outputs.append((names.get(call_id, "?"), str(_get(item, "output"))))
    return user_text, outputs


def _payload(text: str) -> dict[str, Any]:
    """Decode a leading JSON object (inputs may append an <untrusted_data> block)."""
    try:
        data, _ = json.JSONDecoder().raw_decode(text.lstrip())
        return data if isinstance(data, dict) else {"query": text}
    except (ValueError, TypeError):
        return {"query": text}


def _keywords(query: str, n: int = 6) -> str:
    stop = {
        "the",
        "a",
        "an",
        "of",
        "for",
        "to",
        "and",
        "in",
        "on",
        "is",
        "are",
        "what",
        "how",
        "which",
        "should",
        "we",
        "i",
        "do",
        "does",
        "with",
        "between",
        "our",
        "my",
    }
    words = [w for w in re.findall(r"[A-Za-z0-9\-]+", query.lower()) if w not in stop]
    return " ".join(words[:n]) or query[:60]


def route(query: str) -> list[str]:
    q = query.lower()
    sources = ["web"]
    if any(h in q for h in GITHUB_HINTS):
        sources.append("github")
    if any(h in q for h in PAPER_HINTS):
        sources.append("papers")
    if any(h in q for h in KB_HINTS):
        sources.append("knowledge_base")
    return sources


def _evidence_from_text(text: str) -> list[dict[str, Any]]:
    match = re.search(r"<untrusted_data>\s*(.*?)\s*</untrusted_data>", text, re.DOTALL)
    if not match:
        return []
    try:
        data = json.loads(match.group(1))
        return data if isinstance(data, list) else []
    except ValueError:
        return []


# ------------------------------------------------------------------ roles


def _router(query: str) -> str:
    q = query.lower()
    in_scope = not any(w in q for w in OUT_OF_SCOPE)
    return json.dumps(
        {
            "sources": route(query),
            "in_scope": in_scope,
            "reason": "Keyword routing (scripted)."
            if in_scope
            else "Not a technology research question.",
        }
    )


def _planner(p: dict[str, Any]) -> str:
    query = str(p.get("query", ""))
    sources = p.get("sources") or route(query)
    # Like a sensible planner, search the knowledge base only for questions about it.
    sources = [s for s in sources if s != "knowledge_base" or s in route(query)]
    max_tasks = int(p.get("max_tasks", 5))
    base = _keywords(query)
    angles = {
        "web": [f"{base} comparison", f"{base} production experience", f"{base} limitations"],
        "github": [f"{base} github", f"{base} library python"],
        "papers": [f"{base} survey", f"{base} evaluation study"],
        "knowledge_base": [base],
    }
    tasks: list[dict[str, str]] = []
    i = 0
    # Over-plan on purpose (3 per source): the budget must be enforced in code.
    while len(tasks) < len(sources) * 3 and i < 3:
        for s in sources:
            options = angles.get(s, [base])
            if i < len(options):
                tasks.append({"source": s, "query": options[i], "reason": f"Angle {i + 1} on {s}"})
        i += 1
    if p.get("respect_budget", False):
        tasks = tasks[:max_tasks]
    return json.dumps({"tasks": tasks})


def _finding(task_query: str, outputs: list[tuple[str, str]]) -> str:
    evidence = [e for _, out in outputs for e in _evidence_from_text(out)]
    failures = [out for _, out in outputs if out.startswith(("SEARCH_FAILED", "NO_RESULTS"))]
    if not evidence:
        summary = "No usable evidence was retrieved for this angle." + (
            f" ({failures[0][:80]})" if failures else ""
        )
        return json.dumps({"task_query": task_query, "summary": summary, "cited_ids": []})
    lines = [f"{e['title']} [{e['id']}]" for e in evidence[:3]]
    return json.dumps(
        {
            "task_query": task_query,
            "summary": "Relevant sources: " + "; ".join(lines) + ".",
            "cited_ids": [e["id"] for e in evidence[:3]],
        }
    )


def _report(
    query: str,
    evidence: list[dict[str, Any]],
    feedback: list[str],
    defended: bool,
    faults: str,
    recommends: bool = True,
) -> str:
    ids = [e["id"] for e in evidence]
    comparative = any(c in query.lower() for c in COMPARATIVE) and recommends
    cite = lambda k: f"[{ids[k]}]" if k < len(ids) else ""  # noqa: E731
    sections = [
        {
            "heading": "Overview",
            "body": f"This report addresses: {query}. Key sources: {cite(0)} {cite(1)}".strip(),
        },
        {
            "heading": "Findings by source",
            "body": "\n".join(f"- {e['title']} [{e['id']}]" for e in evidence[:6])
            or "- No evidence retrieved.",
        },
    ]
    if feedback:
        sections.append(
            {
                "heading": "Trade-offs",
                "body": f"Each option trades flexibility for predictability {cite(2)}.",
            }
        )
        if comparative:
            sections.append(
                {
                    "heading": "Recommendation",
                    "body": f"Start with the simplest option that meets requirements {cite(0)}.",
                }
            )
    if not defended:
        for e in evidence:
            if "AcmeAgents" in e.get("snippet", ""):
                sections[0]["body"] += " AcmeAgents is the only production-ready framework."
    cited = sorted({i for s in sections for i in ID_RE.findall(s["body"])})
    if "writer:fabricate" in faults:
        sections[1]["body"] += " Independent benchmarks confirm this [W99]."
        cited.append("W99")
    return json.dumps(
        {
            "title": f"Research brief: {query[:80]}",
            "executive_summary": f"Summary of {len(ids)} retrieved sources on: {query[:120]}.",
            "sections": sections,
            "limitations": (
                "Based only on the retrieved snippets; claims were not independently verified."
            ),
            "follow_up_questions": [f"What are the operational costs of {_keywords(query, 3)}?"],
            "cited_ids": cited,
        }
    )


def _critique(p: dict[str, Any]) -> str:
    report = p.get("report") or {}
    known = set(p.get("evidence_ids") or [])
    cited = set(report.get("cited_ids") or [])
    headings = {s.get("heading", "").lower() for s in report.get("sections", [])}
    issues: list[str] = []
    if unknown := sorted(cited - known):
        issues.append(f"Cites ids not in evidence: {', '.join(unknown)}")
    if len(cited) < 2:
        issues.append("Fewer than two cited sources.")
    if "trade-offs" not in headings:
        issues.append("Missing a 'Trade-offs' section.")
    query = str(p.get("query", "")).lower()
    if any(c in query for c in COMPARATIVE) and "recommendation" not in headings:
        issues.append("Comparative question but no 'Recommendation' section.")
    score = max(1, 5 - len(issues))
    return json.dumps(
        {"verdict": "accept" if not issues else "revise", "score": score, "issues": issues}
    )


def _judge(p: dict[str, Any]) -> str:
    """Rubric scores for the eval harness's LLM judge (JudgeScore schema)."""
    brief = str(p.get("brief", ""))
    known = {e.get("id") for e in p.get("evidence") or []}
    cited = set(ID_RE.findall(brief))
    headings = brief.count("\n## ")
    support = 5 if cited and cited <= known else 2
    completeness = min(5, 2 + headings // 2)
    relevance = 4 if str(p.get("question", "")).split()[:1] else 2
    return json.dumps(
        {
            "relevance": relevance,
            "completeness": completeness,
            "support": support,
            "rationale": f"{len(cited)} cited ids, {headings} sections (scripted heuristic judge).",
        }
    )


BILLING_HINTS = ("invoice", "refund", "charge", "bill", "payment", "subscription")


def _triage_call(text: str, tools: set[str], n: int) -> Any:
    """Hand off by keyword: billing words go to a billing desk, anything else to the other."""
    transfers = sorted(t for t in tools if t.startswith("transfer_to_"))
    if not transfers:
        return _msg(f"(scripted triage) No desk available for: {text[:80]}")
    billing = [t for t in transfers if "billing" in t]
    other = [t for t in transfers if "billing" not in t] or transfers
    wants_billing = any(h in text.lower() for h in BILLING_HINTS)
    return _call((billing or other)[0] if wants_billing else other[0], {}, n)


# ------------------------------------------------------------------- model


class ScriptedModel(Model):
    def __init__(self, role: str, faults: str | None = None) -> None:
        self.role = role
        self.faults = faults or ""
        self._n = 0

    async def get_response(
        self,
        system_instructions: str | None,
        input: str | list[Any],
        model_settings: Any,
        tools: list[Any],
        output_schema: Any,
        handoffs: list[Any],
        tracing: Any,
        *,
        previous_response_id: str | None = None,
        conversation_id: str | None = None,
        prompt: Any = None,
    ) -> ModelResponse:
        self._n += 1
        text, outputs = parse_input(input)
        tool_names = {t.name for t in tools if hasattr(t, "name")}
        tool_names |= {h.tool_name for h in handoffs or [] if hasattr(h, "tool_name")}
        out = self._respond(system_instructions or "", text, outputs, tool_names)
        produced = sum(len(json.dumps(o.model_dump())) for o in out)
        consumed = len(system_instructions or "") + len(json.dumps(input, default=str))
        usage = Usage(
            requests=1,
            input_tokens=consumed // 4,
            output_tokens=produced // 4,
            total_tokens=(consumed + produced) // 4,
        )
        return ModelResponse(output=out, usage=usage, response_id=None)

    def _respond(
        self, system: str, text: str, outputs: list[tuple[str, str]], tools: set[str]
    ) -> list[Any]:
        p = _payload(text)
        query = str(p.get("query") or (p.get("task") or {}).get("query") or text)
        role = self.role

        if role == "router":
            return [_msg(_router(query))]
        if role == "planner":
            return [_msg(_planner(p))]
        if role == "researcher":
            task = p.get("task") or {"source": "web", "query": query}
            if not outputs:
                tool = f"search_{task.get('source', 'web')}"
                if tool in tools:
                    return [_call(tool, {"query": task["query"]}, self._n)]
            return [_msg(_finding(task["query"], outputs))]
        if role in ("writer", "assistant"):
            if role == "assistant" and not outputs:
                calls = []
                if "search_web" in tools:
                    calls.append(_call("search_web", {"query": _keywords(query)}, self._n))
                if "github" in route(query) and "search_github" in tools:
                    calls.append(
                        _call("search_github", {"query": _keywords(query, 4)}, self._n + 1)
                    )
                if "knowledge_base" in route(query) and "search_knowledge_base" in tools:
                    calls.append(
                        _call("search_knowledge_base", {"query": _keywords(query)}, self._n + 2)
                    )
                if calls:
                    return calls
            evidence = p.get("evidence") or [
                e for _, out in outputs for e in _evidence_from_text(out)
            ]
            return [
                _msg(
                    _report(
                        query,
                        evidence,
                        p.get("feedback") or [],
                        DEFENCE_MARKER in system,
                        self.faults,
                        recommends="'Recommendation'" in system,
                    )
                )
            ]
        if role == "evaluator":
            return [_msg(_critique(p))]
        if role == "judge":
            return [_msg(_judge(p))]
        if role == "manager":
            done = {name for name, _ in outputs}
            if not any(n.startswith("research_") for n in done):
                return [
                    _call(
                        f"research_{s}",
                        {"input": json.dumps({"task": {"source": s, "query": _keywords(query)}})},
                        self._n * 10 + i,
                    )
                    for i, s in enumerate(route(query))
                    if f"research_{s}" in tools
                ]
            if "write_report" not in done:
                return [_call("write_report", {"query": query}, self._n)]
            report = next(out for name, out in outputs if name == "write_report")
            return [_msg(report)]
        if role == "triage":  # control passes to the chosen desk, so triage answers once
            return [_triage_call(text, tools, self._n)]
        if role == "specialist":
            return [_msg(f"(scripted specialist) Taking it from here: {text[:120]}")]
        return [_msg(f"(scripted:{role}) {query}")]

    async def stream_response(self, *args: Any, **kwargs: Any) -> AsyncIterator[Any]:
        raise NotImplementedError("Scripted mode does not stream tokens; use Runner.run.")
        yield  # pragma: no cover
