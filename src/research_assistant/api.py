"""HTTP API: FastAPI + Server-Sent Events, deployable locally, in Docker or on Vercel.

Endpoints
- GET  /api/health          liveness + configuration summary (no secrets)
- GET  /api/workflows       available workflow patterns
- POST /api/research        run a request; streams progress as SSE, ends with a `result` event
- GET  /api/runs/{run_id}   fetch a stored run (same instance only on serverless)
- GET  /api/me              who you are signed in as, your role and permissions
- POST /api/kb/search       search the knowledge base; you only get what your role may read
- POST /api/kb/documents    add a document to your tenant's knowledge base (admin)
- POST /api/kb/uploads      add a private document only you can search (learner and up)
- GET/DELETE /api/kb/uploads[/all|/{doc_id}]  list or delete uploads (yours; admins: tenant's)

Who may call what (docs/auth-rbac.md):
- sign-in: a Clerk session token, verified locally (RA_CLERK_JWT_KEY, ADR-0006); or, for
  local demos only, the shared RA_ACCESS_TOKEN with the role RA_DEV_ROLE
- roles and permissions: policy/rbac.yaml (ADR-0007); `require()` guards each route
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
from typing import Annotated, Any

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import Response, StreamingResponse
from fastapi.staticfiles import StaticFiles

from research_assistant import __version__
from research_assistant.auth import (
    AuthError,
    ClerkConfig,
    bearer_token,
    principal_from_claims,
    verify_session_token,
)
from research_assistant.chats import (
    DEFAULT_TITLE,
    ChatError,
    ChatStore,
    NewMessage,
    auto_title,
    build_chat_store,
    owner_for,
)
from research_assistant.config import Settings, get_settings
from research_assistant.knowledge import (
    Document,
    KnowledgeError,
    KnowledgeStore,
    build_store,
    moderation_scope,
    new_upload,
    scope_for,
)
from research_assistant.policy import Policy, Principal, get_policy
from research_assistant.prompts import PROMPT_VERSION
from research_assistant.schemas import (
    ChatCreateRequest,
    ChatMessageRequest,
    ChatRenameRequest,
    KbDocumentRequest,
    KbSearchRequest,
    KbUploadRequest,
    ResearchRequest,
)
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
    app.state.policy = get_policy(settings.rbac_policy)  # a broken policy stops start-up
    app.state.policy.permissions_for(settings.dev_role)  # and so does an unknown dev role
    app.state.limiter = RateLimiter(settings.rate_limit_per_minute)
    dsn = settings.database_url.get_secret_value() if settings.database_url else None
    app.state.kb = build_store(dsn, app.state.policy)
    # One store for the API search route and the agents' search_knowledge_base tool.
    app.state.service = ResearchService(settings, knowledge=app.state.kb)
    app.state.chats = build_chat_store(dsn)
    for store in (app.state.kb, app.state.chats):
        verify = getattr(store, "verify", None)
        if verify is not None:
            await verify()  # refuses a database role that would bypass row-level security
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


def policy_dep(request: Request) -> Policy:
    return request.app.state.policy


def _deny(err: AuthError) -> HTTPException:
    headers = {"WWW-Authenticate": "Bearer"} if err.status == 401 else None
    return HTTPException(status_code=err.status, detail=err.reason, headers=headers)


def authenticate(
    request: Request,
    settings: Annotated[Settings, Depends(settings_dep)],
    policy: Annotated[Policy, Depends(policy_dep)],
) -> Principal:
    """The trusted caller. Built from a verified token; the model never sees or sets it."""
    header = request.headers.get("authorization")
    try:
        if settings.clerk_jwt_key:
            cfg = ClerkConfig(
                public_key=settings.clerk_jwt_key,
                authorized_parties=settings.clerk_authorized_parties,
                issuer=settings.clerk_issuer,
                role_claim=settings.clerk_role_claim,
            )
            claims = verify_session_token(bearer_token(header), cfg)
            return principal_from_claims(claims, policy, cfg.role_claim)
        if settings.access_token is not None:  # local demo: one shared identity
            supplied = header.removeprefix("Bearer ").strip() if header else ""
            expected = settings.access_token.get_secret_value()
            if not hmac.compare_digest(supplied.encode(), expected.encode()):
                raise AuthError(401, "Missing or invalid access token.")
            return policy.principal("demo-user", settings.dev_role, via="shared-token")
        return policy.principal("anonymous", settings.dev_role, via="anonymous")
    except AuthError as err:
        raise _deny(err) from None


def require(permission: str | None) -> Any:
    """Route guard: `Depends(require("research:run"))`. Deny by default."""

    def check(principal: Annotated[Principal, Depends(authenticate)]) -> Principal:
        if not principal.can(permission):
            raise HTTPException(
                status_code=403,
                detail=f"Your role ({principal.role}) does not have {permission}.",
            )
        return principal

    return Depends(check)


CORS_METHODS = "GET, POST"
CORS_HEADERS = "Authorization, Content-Type"


@app.middleware("http")
async def cors(request: Request, call_next):  # type: ignore[no-untyped-def]
    """Let the Next.js sign-in screen (another origin) call the API, and nothing else.

    Allowed origins are exactly `RA_CLERK_AUTHORIZED_PARTIES`, the same list the token's
    `azp` must match. No cookies are used (the token travels in `Authorization`), so
    credentials stay off. An unknown origin gets no CORS headers and the browser blocks it.
    """
    origin = request.headers.get("origin")
    settings: Settings | None = getattr(request.app.state, "settings", None)
    if origin is None or settings is None or origin not in settings.clerk_authorized_parties:
        return await call_next(request)  # same-origin, non-browser or unknown origin
    if request.method == "OPTIONS" and "access-control-request-method" in request.headers:
        return Response(
            status_code=204,
            headers={
                "Access-Control-Allow-Origin": origin,
                "Access-Control-Allow-Methods": CORS_METHODS,
                "Access-Control-Allow-Headers": CORS_HEADERS,
                "Access-Control-Max-Age": "600",
                "Vary": "Origin",
            },
        )
    response = await call_next(request)
    response.headers["Access-Control-Allow-Origin"] = origin
    response.headers["Vary"] = "Origin"
    return response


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
        "auth_required": settings.auth_mode != "none",
        "auth_mode": settings.auth_mode,
    }


@app.get("/api/workflows")
def workflows() -> list[dict[str, str]]:
    return [
        {"name": w.name, "pattern": w.pattern, "description": w.description}
        for w in WORKFLOWS.values()
    ]


@app.get("/api/me")
def me(principal: Annotated[Principal, require(None)]) -> dict[str, Any]:
    """Who the API thinks you are. The UI uses this to show or hide controls."""
    return principal.public()


def _check_research(request: Request, principal: Principal, workflow: str) -> None:
    """Checks every research run shares: known workflow, live model allowed, rate limit."""
    if workflow not in WORKFLOWS:
        raise HTTPException(
            status_code=422, detail=f"Unknown workflow. Choose from {sorted(WORKFLOWS)}."
        )
    settings: Settings = request.app.state.settings
    if not settings.is_offline and not principal.can("model:live"):
        raise HTTPException(
            status_code=403,
            detail=f"Your role ({principal.role}) can run offline research only (model:live).",
        )
    request.app.state.limiter.check(client_key(request))


@app.post("/api/research")
async def research(
    body: ResearchRequest,
    request: Request,
    principal: Annotated[Principal, require("research:run")],
) -> StreamingResponse:
    _check_research(request, principal, body.workflow)
    service: ResearchService = request.app.state.service

    async def events() -> AsyncIterator[str]:
        async for event in service.stream(body, user_id=principal.user_id, principal=principal):
            yield f"event: {event.type}\ndata: {event.model_dump_json()}\n\n"

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.get("/api/runs/{run_id}")
def get_run(
    run_id: str, request: Request, principal: Annotated[Principal, require("chats:read:own")]
) -> dict[str, object]:
    service: ResearchService = request.app.state.service
    record = service.store.get(run_id, principal.user_id) if service.store else None
    if record is None:
        raise HTTPException(status_code=404, detail="Run not found.")
    return record


@app.post("/api/kb/search")
async def kb_search(
    body: KbSearchRequest, request: Request, principal: Annotated[Principal, require("kb:search")]
) -> dict[str, Any]:
    """Only chunks the caller may read, filtered before ranking (ADR-0011).

    `scope` is echoed so learners can see exactly what the store was told about them.
    """
    policy: Policy = request.app.state.policy
    store: KnowledgeStore = request.app.state.kb
    scope = scope_for(principal, policy)
    hits = await store.search(body.query, scope, k=body.k)
    return {
        "backend": store.backend,
        "scope": scope.public(policy.spec.access_levels),
        "hits": [h.public() for h in hits],
    }


@app.post("/api/kb/documents", status_code=201)
async def kb_add_document(
    body: KbDocumentRequest, request: Request, principal: Annotated[Principal, require("kb:ingest")]
) -> dict[str, Any]:
    policy: Policy = request.app.state.policy
    store: KnowledgeStore = request.app.state.kb
    scope = scope_for(principal, policy)
    doc = Document(
        doc_id=body.doc_id,
        title=body.title,
        body=body.body,
        access_level=body.access_level,
        tenant_id=scope.tenant_id,  # from the token, never from the body
        allowed_roles=tuple(body.allowed_roles),
        owner_id=principal.user_id,
        source="api",
    )
    try:
        chunks = await store.ingest(doc, scope)
    except KnowledgeError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    return {"doc_id": doc.doc_id, "tenant_id": doc.tenant_id, "chunks": chunks}


# ------------------------------------------------------- private uploads (step 5b)
# An upload is searchable by its owner only: by `kb search` and by their agents. Admins with
# kb:moderate can list and delete uploads in their tenant, but their searches never include
# them (red-team case F5). Someone else's upload answers 404, as if it did not exist.

UPLOAD_NOT_FOUND = "Upload not found."


@app.post("/api/kb/uploads", status_code=201)
async def kb_upload(
    body: KbUploadRequest, request: Request, principal: Annotated[Principal, require("kb:upload")]
) -> dict[str, Any]:
    policy: Policy = request.app.state.policy
    store: KnowledgeStore = request.app.state.kb
    doc = new_upload(body.title, body.body, principal)
    try:
        chunks = await store.upload(doc, scope_for(principal, policy))
    except KnowledgeError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    return {"doc_id": doc.doc_id, "title": doc.title, "chunks": chunks, "private": True}


@app.get("/api/kb/uploads")
async def kb_my_uploads(
    request: Request, principal: Annotated[Principal, require("kb:upload")]
) -> dict[str, Any]:
    policy: Policy = request.app.state.policy
    uploads = await request.app.state.kb.list_uploads(scope_for(principal, policy))
    return {"uploads": [u.public() for u in uploads]}


@app.get("/api/kb/uploads/all")
async def kb_all_uploads(
    request: Request, principal: Annotated[Principal, require("kb:moderate")]
) -> dict[str, Any]:
    policy: Policy = request.app.state.policy
    scope = moderation_scope(principal, policy)
    uploads = await request.app.state.kb.list_uploads(scope)
    return {"tenant_id": scope.tenant_id, "uploads": [u.public() for u in uploads]}


@app.delete("/api/kb/uploads/{doc_id}", status_code=204)
async def kb_delete_upload(
    doc_id: str, request: Request, principal: Annotated[Principal, require("kb:upload")]
) -> Response:
    policy: Policy = request.app.state.policy
    scope = (
        moderation_scope(principal, policy)
        if principal.can("kb:moderate")
        else scope_for(principal, policy)
    )
    if not await request.app.state.kb.delete_upload(doc_id, scope):
        raise HTTPException(status_code=404, detail=UPLOAD_NOT_FOUND)
    return Response(status_code=204)


# ------------------------------------------------------------------ saved chats
# Every route builds the owner from the token (owner_for) and passes it to the store. Another
# user's chat, a deleted chat and an id that never existed all get the same 404: a 403 would
# confirm that the chat exists (docs/saved-chats.md).

CHAT_NOT_FOUND = "Chat not found."


def _chats(request: Request) -> ChatStore:
    store: ChatStore = request.app.state.chats
    return store


@app.get("/api/chats")
async def chat_list(
    request: Request, principal: Annotated[Principal, require("chats:read:own")]
) -> dict[str, Any]:
    store = _chats(request)
    chats = await store.list_chats(owner_for(principal))
    return {"backend": store.backend, "chats": [c.public() for c in chats]}


@app.post("/api/chats", status_code=201)
async def chat_create(
    body: ChatCreateRequest,
    request: Request,
    principal: Annotated[Principal, require("chats:write:own")],
) -> dict[str, Any]:
    try:
        conv = await _chats(request).create(owner_for(principal), body.title or DEFAULT_TITLE)
    except ChatError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    return conv.public(with_messages=True)


# Declared before /api/chats/{chat_id}, or "export" would be taken for a chat id.
@app.get("/api/chats/export")
async def chat_export(
    request: Request, principal: Annotated[Principal, require("chats:read:own")]
) -> dict[str, Any]:
    owner = owner_for(principal)
    chats = await _chats(request).export(owner)
    return {
        "user_id": owner.user_id,
        "tenant_id": owner.tenant_id,
        "exported_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "chats": [c.public(with_messages=True) for c in chats],
    }


@app.get("/api/chats/{chat_id}")
async def chat_get(
    chat_id: str, request: Request, principal: Annotated[Principal, require("chats:read:own")]
) -> dict[str, Any]:
    conv = await _chats(request).get(owner_for(principal), chat_id)
    if conv is None:
        raise HTTPException(status_code=404, detail=CHAT_NOT_FOUND)
    return conv.public(with_messages=True)


@app.patch("/api/chats/{chat_id}")
async def chat_rename(
    chat_id: str,
    body: ChatRenameRequest,
    request: Request,
    principal: Annotated[Principal, require("chats:write:own")],
) -> dict[str, Any]:
    owner = owner_for(principal)
    store = _chats(request)
    try:
        renamed = await store.rename(owner, chat_id, body.title)
    except ChatError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    conv = await store.get(owner, chat_id) if renamed else None
    if conv is None:
        raise HTTPException(status_code=404, detail=CHAT_NOT_FOUND)
    return conv.public()


@app.delete("/api/chats/{chat_id}", status_code=204)
async def chat_delete(
    chat_id: str, request: Request, principal: Annotated[Principal, require("chats:write:own")]
) -> Response:
    if not await _chats(request).delete(owner_for(principal), chat_id):
        raise HTTPException(status_code=404, detail=CHAT_NOT_FOUND)
    return Response(status_code=204)


@app.post("/api/chats/{chat_id}/messages", status_code=201)
async def chat_send(
    chat_id: str,
    body: ChatMessageRequest,
    request: Request,
    principal: Annotated[Principal, require("research:run")],
) -> dict[str, Any]:
    """Ask a question inside a saved chat: run the research, then save both sides.

    Earlier messages are not sent to the model: each question is researched on its own.
    """
    if not principal.can("chats:write:own"):
        raise HTTPException(
            status_code=403,
            detail=f"Your role ({principal.role}) does not have chats:write:own.",
        )
    owner = owner_for(principal)
    store = _chats(request)
    conv = await store.get(owner, chat_id)
    if conv is None:
        raise HTTPException(status_code=404, detail=CHAT_NOT_FOUND)
    _check_research(request, principal, body.workflow)
    service: ResearchService = request.app.state.service
    outcome = await service.run(
        ResearchRequest(query=body.query, workflow=body.workflow),
        user_id=principal.user_id,
        principal=principal,
    )
    saved = await store.add_messages(
        owner,
        chat_id,
        [
            NewMessage("user", body.query),
            NewMessage("assistant", outcome.markdown, outcome.metrics.run_id),
        ],
    )
    if saved is None:  # deleted while the research ran
        raise HTTPException(status_code=404, detail=CHAT_NOT_FOUND)
    if not conv.messages and conv.title == DEFAULT_TITLE:
        await store.rename(owner, chat_id, auto_title(body.query))
    return {
        "chat_id": conv.id,
        "status": outcome.status,
        "messages": [m.public() for m in saved],
    }


# Locally (uvicorn/Docker) serve the UI from ./public. On Vercel the platform serves
# public/ from its CDN, and the docs say not to mount it, so we skip it there.
if not os.getenv("VERCEL") and PUBLIC_DIR.is_dir():
    app.mount("/", StaticFiles(directory=PUBLIC_DIR, html=True), name="ui")
