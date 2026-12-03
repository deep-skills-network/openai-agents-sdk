"""HTTP API: FastAPI + Server-Sent Events, deployable locally, in Docker or on Vercel.

Endpoints
- GET  /api/health          liveness + configuration summary (no secrets)
- GET  /api/workflows       available workflow patterns
- POST /api/research        run a request; streams progress as SSE, ends with a `result` event
- GET  /api/runs/{run_id}   fetch a stored run (same instance only on serverless)

Protection for a public demo that spends *your* model budget:
- optional shared access token (RA_ACCESS_TOKEN), compared in constant time
- per-client rate limit (in-memory: per instance, so approximate on serverless)
- per-run cost/time/search budgets enforced by the service
"""

from __future__ import annotations

import hmac
import os
import time
from collections import defaultdict, deque
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles

from research_assistant import __version__
from research_assistant.config import Settings, get_settings
from research_assistant.prompts import PROMPT_VERSION
from research_assistant.schemas import ResearchRequest
from research_assistant.service import ResearchService
from research_assistant.workflows import WORKFLOWS

PUBLIC_DIR = Path(__file__).resolve().parents[2] / "public"


class RateLimiter:
    """Sliding-window limiter, per process.

    Use a shared store (e.g. Redis) when you need accuracy across instances.
    """

    def __init__(self, per_minute: int) -> None:
        self.per_minute = per_minute
        self.hits: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str) -> None:
        now = time.monotonic()
        window = self.hits[key]
        while window and now - window[0] > 60:
            window.popleft()
        if len(window) >= self.per_minute:
            raise HTTPException(
                status_code=429, detail="Rate limit exceeded; try again in a minute."
            )
        window.append(now)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    app.state.settings = settings
    app.state.service = ResearchService(settings)
    app.state.limiter = RateLimiter(settings.rate_limit_per_minute)
    yield


app = FastAPI(
    title="Engineering Research Assistant",
    version=__version__,
    lifespan=lifespan,
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
)


def settings_dep(request: Request) -> Settings:
    return request.app.state.settings


def client_key(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    return forwarded.split(",")[0].strip() or (request.client.host if request.client else "unknown")


def require_access(request: Request, settings: Annotated[Settings, Depends(settings_dep)]) -> str:
    """Return a trusted user id. The model never sees or sets this."""
    expected = settings.access_token
    if expected is None:
        return "anonymous"
    header = request.headers.get("authorization", "")
    supplied = header.removeprefix("Bearer ").strip()
    if not hmac.compare_digest(supplied.encode(), expected.get_secret_value().encode()):
        raise HTTPException(status_code=401, detail="Missing or invalid access token.")
    return "demo-user"


@app.middleware("http")
async def security_headers(request: Request, call_next):  # type: ignore[no-untyped-def]
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    response.headers.setdefault("X-Frame-Options", "DENY")
    return response


@app.get("/api/health")
def health(settings: Annotated[Settings, Depends(settings_dep)]) -> dict[str, object]:
    return {
        "status": "ok",
        "version": __version__,
        "prompt_version": PROMPT_VERSION,
        "environment": settings.environment,
        "model_provider": settings.model_provider.value,
        "search_backend": settings.search_backend.value,
        "offline": settings.is_offline,
        "auth_required": settings.access_token is not None,
    }


@app.get("/api/workflows")
def workflows() -> list[dict[str, str]]:
    return [
        {"name": w.name, "pattern": w.pattern, "description": w.description}
        for w in WORKFLOWS.values()
    ]


@app.post("/api/research")
async def research(
    body: ResearchRequest,
    request: Request,
    user_id: Annotated[str, Depends(require_access)],
) -> StreamingResponse:
    if body.workflow not in WORKFLOWS:
        raise HTTPException(
            status_code=422, detail=f"Unknown workflow. Choose from {sorted(WORKFLOWS)}."
        )
    request.app.state.limiter.check(client_key(request))
    service: ResearchService = request.app.state.service

    async def events() -> AsyncIterator[str]:
        async for event in service.stream(body, user_id=user_id):
            yield f"event: {event.type}\ndata: {event.model_dump_json()}\n\n"

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.get("/api/runs/{run_id}")
def get_run(
    run_id: str, request: Request, user_id: Annotated[str, Depends(require_access)]
) -> dict[str, object]:
    service: ResearchService = request.app.state.service
    record = service.store.get(run_id, user_id) if service.store else None
    if record is None:
        raise HTTPException(status_code=404, detail="Run not found.")
    return record


# Locally (uvicorn/Docker) serve the UI from ./public. On Vercel the platform serves
# public/ from its CDN, and the docs say not to mount it, so we skip it there.
if not os.getenv("VERCEL") and PUBLIC_DIR.is_dir():
    app.mount("/", StaticFiles(directory=PUBLIC_DIR, html=True), name="ui")
