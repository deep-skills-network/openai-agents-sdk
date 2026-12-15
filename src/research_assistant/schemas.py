"""Typed data contracts between workflow stages.

Agents never pass free text to each other when a schema would do. Every
stage boundary is a Pydantic model, so a malformed model output fails loudly
at the boundary instead of silently corrupting the next stage.
"""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class SourceKind(StrEnum):
    WEB = "web"
    GITHUB = "github"
    PAPERS = "papers"
    # The organisation's own documents (step 5). Searched only within the signed-in user's
    # scope, which comes from the verified token, never from the model (ADR-0011).
    KB = "knowledge_base"


# Sources on the public internet: providers, cassettes, faults and the drift check.
EXTERNAL_SOURCES: tuple[SourceKind, ...] = (SourceKind.WEB, SourceKind.GITHUB, SourceKind.PAPERS)


# ------------------------------------------------------------------ requests


class ResearchRequest(BaseModel):
    query: str = Field(min_length=8, max_length=500)
    workflow: str = "chain"
    session_id: str | None = None

    @field_validator("query")
    @classmethod
    def _strip(cls, v: str) -> str:
        return " ".join(v.split())


class KbSearchRequest(BaseModel):
    """POST /api/kb/search. Who may read what comes from the token, never from this body."""

    model_config = ConfigDict(extra="forbid")
    query: str = Field(min_length=2, max_length=300)
    k: int = Field(default=5, ge=1, le=10)


class ChatCreateRequest(BaseModel):
    """POST /api/chats. The owner comes from the token; `extra="forbid"` makes an attempt to
    send `user_id` or `tenant_id` a 422."""

    model_config = ConfigDict(extra="forbid")
    title: str | None = Field(default=None, min_length=1, max_length=200)


class ChatRenameRequest(BaseModel):
    """PATCH /api/chats/{chat_id}."""

    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=1, max_length=200)


class ChatMessageRequest(BaseModel):
    """POST /api/chats/{chat_id}/messages: ask a question inside a saved chat."""

    model_config = ConfigDict(extra="forbid")
    query: str = Field(min_length=8, max_length=500)
    workflow: str = "chain"

    @field_validator("query")
    @classmethod
    def _strip(cls, v: str) -> str:
        return " ".join(v.split())


class KbDocumentRequest(BaseModel):
    """POST /api/kb/documents. The tenant and owner come from the token, not from here, and
    `extra="forbid"` turns an attempt to send them into a 422."""

    model_config = ConfigDict(extra="forbid")
    doc_id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{1,62}$")
    title: str = Field(min_length=2, max_length=200)
    body: str = Field(min_length=2, max_length=20_000)
    access_level: str
    allowed_roles: list[str] = Field(default_factory=list, max_length=5)

    @field_validator("doc_id")
    @classmethod
    def _not_an_upload_id(cls, value: str) -> str:
        # "upload-" is reserved for private uploads, so a shared document can never replace one.
        if value.startswith("upload-"):
            raise ValueError("ids starting with 'upload-' are reserved for private uploads")
        return value


class KbUploadRequest(BaseModel):
    """POST /api/kb/uploads: a private document only its uploader can search (step 5b).

    The id, tenant, owner, access level and privacy are set by the server. `extra="forbid"`
    turns an attempt to send any of them (say `"private": false`) into a 422.
    """

    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=2, max_length=200)
    body: str = Field(min_length=2, max_length=20_000)


class RouteDecision(BaseModel):
    """Output of the router agent (routing pattern)."""

    sources: list[SourceKind] = Field(min_length=1, max_length=len(SourceKind))
    in_scope: bool = Field(
        description="False if the request is not a technology research question."
    )
    reason: str = Field(description="One sentence explaining the choice.")


class SearchTask(BaseModel):
    source: SourceKind
    query: str = Field(min_length=2, max_length=200)
    reason: str


class ResearchPlan(BaseModel):
    """Output of the planner agent. The budget is enforced in code, not by the prompt."""

    tasks: list[SearchTask] = Field(min_length=1)


# ------------------------------------------------------------------ evidence


class Evidence(BaseModel):
    """One retrieved item. `id` is what citations must point to."""

    id: str = Field(pattern=r"^[A-Z]\d+$", description="Stable citation id, e.g. W1, G2, P3, K1")
    source: SourceKind
    title: str
    url: str
    snippet: str = Field(max_length=2_000)
    retrieved_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    untrusted: bool = True  # external content is data, never instructions


class SourceResult(BaseModel):
    """Result of one search task; failures are values, not exceptions."""

    task: SearchTask
    evidence: list[Evidence] = Field(default_factory=list)
    error: str | None = None

    @property
    def ok(self) -> bool:
        return self.error is None


class Finding(BaseModel):
    """A researcher agent's summary of one task's evidence."""

    task_query: str
    summary: str
    cited_ids: list[str] = Field(default_factory=list)


# ------------------------------------------------------------------- reports


class ReportSection(BaseModel):
    heading: str
    body: str = Field(description="Markdown. Cite evidence inline as [W1], [G2], [P3].")


class Report(BaseModel):
    title: str
    executive_summary: str = Field(description="Two to four sentences.")
    sections: list[ReportSection] = Field(min_length=1)
    limitations: str = Field(description="What the evidence does not support. Never empty.")
    follow_up_questions: list[str] = Field(default_factory=list, max_length=5)
    cited_ids: list[str] = Field(default_factory=list)

    def to_markdown(self, evidence: list[Evidence] | None = None) -> str:
        parts = [f"# {self.title}", "", self.executive_summary, ""]
        for s in self.sections:
            parts += [f"## {s.heading}", "", s.body, ""]
        parts += ["## Limitations", "", self.limitations, ""]
        if self.follow_up_questions:
            parts += ["## Follow-up questions", ""]
            parts += [f"- {q}" for q in self.follow_up_questions] + [""]
        if evidence:
            used = {e.id: e for e in evidence if e.id in set(self.cited_ids)}
            if used:
                parts += ["## Sources", ""]
                parts += [f"- [{i}] [{e.title}]({e.url})" for i, e in sorted(used.items())]
        return "\n".join(parts).strip() + "\n"


class Critique(BaseModel):
    """Output of the evaluator agent (evaluator-optimizer pattern)."""

    verdict: Literal["accept", "revise"]
    score: int = Field(ge=1, le=5)
    issues: list[str] = Field(default_factory=list, max_length=8)


# ------------------------------------------------------------- run telemetry


class SourceStats(BaseModel):
    """Per-source health for one run. Aggregated across runs these are SLIs:
    a provider that starts returning nothing shows up here before users complain."""

    searches: int = 0
    empty: int = 0
    failed: int = 0
    contract_violations: int = 0
    evidence: int = 0


class RunMetrics(BaseModel):
    run_id: str
    workflow: str
    model: str
    requests: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0
    tool_calls: int = 0
    searches: int = 0
    failed_sources: int = 0
    empty_results: int = 0
    contract_violations: int = 0
    source_stats: dict[str, SourceStats] = Field(default_factory=dict)
    refinements: int = 0
    duration_s: float = 0.0
    guardrail_trips: list[str] = Field(default_factory=list)
    # Tools or sources the caller's role was refused (policy/rbac.yaml). A planned
    # restriction, not a failure: it does not degrade the run status.
    access_denials: list[str] = Field(default_factory=list)


class ResearchOutcome(BaseModel):
    status: Literal["succeeded", "degraded", "rejected", "failed"]
    report: Report | None = None
    evidence: list[Evidence] = Field(default_factory=list)
    metrics: RunMetrics
    message: str = ""

    @property
    def markdown(self) -> str:
        if self.report is None:
            return f"**{self.status}**: {self.message}\n"
        return self.report.to_markdown(self.evidence)


class ProgressEvent(BaseModel):
    """Application-level progress, streamed to UIs (not model token deltas)."""

    type: Literal["status", "warning", "result", "error"]
    message: str = ""
    outcome: ResearchOutcome | None = None
