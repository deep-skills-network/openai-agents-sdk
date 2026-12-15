"""The application service: one entry point for CLI, API, notebooks and evals.

Responsibilities that do not belong in any single workflow live here:
input screening, the run deadline, one trace per run, error-to-status
mapping, metrics, persistence and progress streaming.
"""

from __future__ import annotations

import asyncio
import contextlib
import time
from collections.abc import AsyncIterator
from typing import Any

import structlog
from agents import (
    MaxTurnsExceeded,
    ModelBehaviorError,
    OutputGuardrailTripwireTriggered,
    gen_trace_id,
    trace,
)

from research_assistant.budget import BudgetExceededError, RunBudget
from research_assistant.config import Settings
from research_assistant.context import ResearchContext
from research_assistant.guardrails import screen_query
from research_assistant.knowledge import KnowledgeSearch, KnowledgeStore, build_store, scope_for
from research_assistant.llm.cassette import CassetteMissError
from research_assistant.llm.providers import ModelFactory
from research_assistant.observability import configure
from research_assistant.policy import AccessDeniedError, Principal, get_policy
from research_assistant.prompts import PROMPT_VERSION
from research_assistant.schemas import (
    ProgressEvent,
    ResearchOutcome,
    ResearchRequest,
    RunMetrics,
    SourceKind,
)
from research_assistant.store import RunStore
from research_assistant.tools.http import make_client
from research_assistant.tools.sources import build_providers
from research_assistant.workflows import (
    WORKFLOWS,
    GroundingError,
    NoEvidenceError,
    OutOfScopeError,
    WorkflowError,
)

log = structlog.get_logger("research_assistant.service")


class ResearchService:
    def __init__(
        self,
        settings: Settings,
        *,
        faults: str | None = None,
        store: RunStore | None = None,
        persist: bool = True,
        knowledge: KnowledgeStore | None = None,
    ) -> None:
        self.settings = settings
        self.faults = faults
        self.models = ModelFactory(settings, faults=faults)
        self.store = store or (RunStore(settings.data_dir) if persist else None)
        self.policy = get_policy(settings.rbac_policy)
        # The API passes its own store (verified at start-up). The CLI, notebooks and evals
        # get the in-memory fixtures, or Postgres when RA_DATABASE_URL is set.
        if knowledge is None:
            dsn = settings.database_url.get_secret_value() if settings.database_url else None
            knowledge = build_store(dsn, self.policy)
        self.knowledge = knowledge
        configure(settings)

    def _new_context(self, http: Any, user_id: str) -> ResearchContext:
        s = self.settings
        ctx = ResearchContext(
            settings=s,
            models=self.models,
            providers=build_providers(s, http, self.faults, self.models.cassette),
            http=http,
            budget=RunBudget(
                max_searches=s.max_searches,
                max_refinements=s.max_refinements,
                max_cost_usd=s.max_cost_usd,
                timeout_s=s.run_timeout_s,
                model=self.models.label,
            ),
            user_id=user_id,
        )
        # The scope is read from ctx.principal at each search, after `stream` has set it
        # from the verified token. The model can only pass a query.
        ctx.providers[SourceKind.KB] = KnowledgeSearch(
            self.knowledge, lambda: scope_for(ctx.principal, self.policy)
        )
        return ctx

    async def stream(
        self,
        request: ResearchRequest,
        *,
        user_id: str = "anonymous",
        principal: Principal | None = None,
    ) -> AsyncIterator[ProgressEvent]:
        """Run a request, yielding progress events and finally one `result` event.

        `principal` comes from the API's verified token. Without one (CLI, notebooks,
        evals) the run uses the local operator's role.
        """
        workflow = WORKFLOWS.get(request.workflow)
        if workflow is None:
            raise ValueError(
                f"unknown workflow {request.workflow!r}; choose from {sorted(WORKFLOWS)}"
            )

        async with make_client(
            timeout_s=self.settings.tool_timeout_s, user_agent=self.settings.http_user_agent
        ) as http:
            ctx = self._new_context(http, user_id)
            if principal is not None:
                ctx.principal = principal
            bound = log.bind(
                run_id=ctx.run_id, workflow=workflow.name, prompt_version=PROMPT_VERSION
            )
            started = time.monotonic()
            status: str = "succeeded"
            message = ""
            report = None

            if reason := screen_query(request.query):
                status, message = "rejected", reason
            else:
                trace_id = gen_trace_id()
                ctx.emit(f"Run {ctx.run_id} started ({workflow.pattern}).")
                task = asyncio.create_task(self._execute(ctx, workflow, request.query, trace_id))
                while not task.done():
                    getter = asyncio.create_task(ctx.events.get())
                    done, _ = await asyncio.wait(
                        {getter, task}, return_when=asyncio.FIRST_COMPLETED
                    )
                    if getter in done:
                        yield getter.result()
                    else:
                        getter.cancel()
                        with contextlib.suppress(asyncio.CancelledError):
                            await getter
                while not ctx.events.empty():
                    yield ctx.events.get_nowait()
                try:
                    report = task.result()
                    if ctx.failed_sources or ctx.guardrail_trips or ctx.evidence.injection_flags:
                        status = "degraded"
                        message = (
                            "Completed with failed sources or guardrail warnings; see metrics."
                        )
                except AccessDeniedError as exc:
                    status, message = "rejected", f"Not allowed for your role: {exc}"
                except OutOfScopeError as exc:
                    status, message = "rejected", f"Out of scope: {exc}"
                except (NoEvidenceError, GroundingError) as exc:
                    status, message = "failed", str(exc)
                except OutputGuardrailTripwireTriggered as exc:
                    info = exc.guardrail_result.output.output_info
                    ctx.guardrail_trips.append(f"output guardrail: {info}")
                    status, message = "failed", "Report failed the grounding check (fail closed)."
                except BudgetExceededError as exc:
                    status, message = "failed", f"Stopped safely: {exc}"
                except TimeoutError:
                    status, message = (
                        "failed",
                        f"Stopped safely: run exceeded {self.settings.run_timeout_s:.0f}s",
                    )
                except MaxTurnsExceeded as exc:
                    status, message = "failed", f"Agent exceeded max turns: {exc}"
                except ModelBehaviorError as exc:
                    status, message = "failed", f"Model returned invalid output: {exc}"
                except WorkflowError as exc:
                    status, message = "failed", str(exc)
                except CassetteMissError as exc:
                    status, message = "failed", f"Cassette replay miss: {exc}"
                except Exception as exc:  # last resort: never leak a stack trace to users
                    bound.exception("run.crashed")
                    status, message = (
                        "failed",
                        f"Internal error ({type(exc).__name__}). Run id {ctx.run_id}.",
                    )

            b = ctx.budget
            metrics = RunMetrics(
                run_id=ctx.run_id,
                workflow=workflow.name,
                model=self.models.label,
                requests=b.requests,
                input_tokens=b.input_tokens,
                output_tokens=b.output_tokens,
                cost_usd=round(b.cost_usd, 6),
                tool_calls=ctx.tool_calls,
                searches=b.searches_used,
                failed_sources=ctx.failed_sources,
                empty_results=sum(st.empty for st in ctx.source_stats.values()),
                contract_violations=sum(st.contract_violations for st in ctx.source_stats.values()),
                source_stats=ctx.source_stats,
                refinements=b.refinements_used,
                duration_s=round(time.monotonic() - started, 3),
                guardrail_trips=ctx.guardrail_trips + ctx.evidence.injection_flags,
                access_denials=ctx.access_denials,
            )
            outcome = ResearchOutcome(
                status=status,  # type: ignore[arg-type]
                report=report,
                evidence=ctx.evidence.all(),
                metrics=metrics,
                message=message,
            )
            bound.info(
                "run.finished", status=status, **metrics.model_dump(exclude={"run_id", "workflow"})
            )
            if self.models.cassette is not None and self.models.cassette.mode == "record":
                self.models.cassette.save()
            if self.store is not None:
                try:
                    await self.store.save(request.query, user_id, outcome)
                except Exception:  # persistence must not destroy a finished result
                    bound.exception("run.persist_failed")
            yield ProgressEvent(type="result", message=status, outcome=outcome)

    async def _execute(self, ctx: ResearchContext, workflow: Any, query: str, trace_id: str) -> Any:
        with trace(
            f"research:{workflow.name}",
            trace_id=trace_id,
            group_id=ctx.run_id,
            metadata={
                "prompt_version": PROMPT_VERSION,
                "workflow": workflow.name,
                "user": ctx.user_id,
            },
        ):
            async with asyncio.timeout(self.settings.run_timeout_s):
                return await workflow.run(ctx, query)

    async def run(
        self,
        request: ResearchRequest,
        *,
        user_id: str = "anonymous",
        principal: Principal | None = None,
    ) -> ResearchOutcome:
        """Convenience: run to completion and return the outcome."""
        outcome: ResearchOutcome | None = None
        async for event in self.stream(request, user_id=user_id, principal=principal):
            if event.type == "result":
                outcome = event.outcome
        assert outcome is not None
        return outcome
