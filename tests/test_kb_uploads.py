"""Private uploads in the knowledge base (plan step 5b, ADR-0011, red-team F5).

What these tests pin down:
- An upload is found only by the user who sent it, never by another user of any role.
- Admins can list and delete uploads in their tenant (kb:moderate), but never search them.
- Upload ids are made by the server, and shared documents cannot use them.
- Deleting an upload removes its text and embeddings, so search can no longer find it.

The store tests run against memory always and against Postgres when RA_TEST_DATABASE_URL is
set (CI `postgres` job). The Postgres database outlives the run, so every test uses a tenant
and users of its own.
"""

from __future__ import annotations

import os
import uuid
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from research_assistant.config import Settings
from research_assistant.knowledge import (
    MAX_UPLOADS_PER_USER,
    Document,
    KnowledgeError,
    KnowledgeStore,
    MemoryKnowledgeStore,
    PostgresKnowledgeStore,
    moderation_scope,
    new_upload,
    scope_for,
)
from research_assistant.policy import Principal, get_policy
from research_assistant.schemas import ResearchRequest
from research_assistant.service import ResearchService
from tests.test_auth_rbac import PUBLIC, UI, token

POLICY = get_policy()
TEST_DSN = os.environ.get("RA_TEST_DATABASE_URL")
needs_postgres = pytest.mark.skipif(not TEST_DSN, reason="RA_TEST_DATABASE_URL not set")

NOTES_TITLE = "My course pricing negotiation notes"
NOTES_BODY = (
    "Course pricing negotiation notes: the partner asked for a 30 percent discount on the "
    "January cohort; I offered 15 percent for a group of ten learners."
)
NOTES_QUERY = "course pricing negotiation notes discount"


def _org() -> str:
    return f"org_upload_{uuid.uuid4().hex[:8]}"


def who(user: str, role: str, org: str | None) -> Principal:
    return POLICY.principal(user, role, org_id=org, via="clerk")


async def found(store: KnowledgeStore, p: Principal, query: str = NOTES_QUERY) -> set[str]:
    return {h.doc_id for h in await store.search(query, scope_for(p, POLICY), k=10)}


@pytest.fixture(params=["memory", pytest.param("postgres", marks=needs_postgres)])
async def store(request: pytest.FixtureRequest) -> KnowledgeStore:
    if request.param == "memory":
        return MemoryKnowledgeStore.seeded(POLICY)
    assert TEST_DSN
    pg = PostgresKnowledgeStore(TEST_DSN, POLICY)
    await pg.verify()
    return pg


async def put(store: KnowledgeStore, p: Principal, title: str = NOTES_TITLE) -> str:
    doc = new_upload(title, NOTES_BODY, p)
    assert await store.upload(doc, scope_for(p, POLICY)) >= 1
    return doc.doc_id


# ------------------------------------------------------------------ who finds what


async def test_only_the_owner_finds_an_upload(store: KnowledgeStore) -> None:
    org = _org()
    alice, bob = who("alice", "learner", org), who("bob", "learner", org)
    doc_id = await put(store, alice)
    assert doc_id.startswith("upload-") and len(doc_id) == len("upload-") + 12
    assert doc_id in await found(store, alice)
    assert doc_id not in await found(store, bob)
    assert doc_id not in await found(store, who("carol", "analyst", org))
    assert doc_id not in await found(store, who("dana", "admin", org)), "admins never search"
    assert doc_id not in await found(store, who("alice", "learner", _org())), "other tenant"


async def test_a_moderation_scope_never_widens_a_search(store: KnowledgeStore) -> None:
    org = _org()
    doc_id = await put(store, who("alice", "learner", org))
    mod = moderation_scope(who("dana", "admin", org), POLICY)
    assert doc_id not in {h.doc_id for h in await store.search(NOTES_QUERY, mod, k=10)}


async def test_listing_uploads(store: KnowledgeStore) -> None:
    org = _org()
    alice, bob = who("alice", "learner", org), who("bob", "learner", org)
    mine = await put(store, alice)
    theirs = await put(store, bob)
    assert [u.doc_id for u in await store.list_uploads(scope_for(alice, POLICY))] == [mine]
    assert [u.doc_id for u in await store.list_uploads(scope_for(bob, POLICY))] == [theirs]
    every = await store.list_uploads(moderation_scope(who("dana", "admin", org), POLICY))
    assert {(u.doc_id, u.owner_id) for u in every} == {(mine, "alice"), (theirs, "bob")}
    assert all(u.title == NOTES_TITLE for u in every)


def test_only_admins_get_a_moderation_scope() -> None:
    org = _org()
    for role in ("viewer", "learner", "analyst", "approver"):
        with pytest.raises(KnowledgeError, match="kb:moderate"):
            moderation_scope(who("u", role, org), POLICY)
    assert moderation_scope(who("u", "admin", org), POLICY).moderate


# ---------------------------------------------------------------------- deleting


async def test_another_user_cannot_delete_an_upload(store: KnowledgeStore) -> None:
    org = _org()
    alice, bob = who("alice", "learner", org), who("bob", "learner", org)
    doc_id = await put(store, alice)
    assert not await store.delete_upload(doc_id, scope_for(bob, POLICY))
    assert not await store.delete_upload(doc_id, scope_for(who("dana", "admin", org), POLICY)), (
        "an admin's plain scope is not enough: deleting others' uploads needs moderation"
    )
    assert doc_id in await found(store, alice)


async def test_owner_delete_removes_the_text(store: KnowledgeStore) -> None:
    org = _org()
    alice = who("alice", "learner", org)
    doc_id = await put(store, alice)
    assert await store.delete_upload(doc_id, scope_for(alice, POLICY))
    assert doc_id not in await found(store, alice)
    assert await store.list_uploads(scope_for(alice, POLICY)) == []
    assert not await store.delete_upload(doc_id, scope_for(alice, POLICY)), "already gone"


async def test_moderator_can_delete_any_upload_in_the_tenant(store: KnowledgeStore) -> None:
    org = _org()
    alice = who("alice", "learner", org)
    doc_id = await put(store, alice)
    outsider = moderation_scope(who("erin", "admin", _org()), POLICY)
    assert not await store.delete_upload(doc_id, outsider), "moderation stays in its tenant"
    assert await store.delete_upload(doc_id, moderation_scope(who("dana", "admin", org), POLICY))
    assert doc_id not in await found(store, alice)


async def test_delete_upload_never_touches_shared_documents(store: KnowledgeStore) -> None:
    admin = who("dana", "admin", None)
    mod = moderation_scope(admin, POLICY)
    assert not await store.delete_upload("vendor-pricing-contract", mod)
    if isinstance(store, MemoryKnowledgeStore):
        hits = await store.search("vendor pricing contract", scope_for(admin, POLICY), k=3)
        assert "vendor-pricing-contract" in {h.doc_id for h in hits}


# ------------------------------------------------------------------- upload rules


async def test_upload_rules(store: KnowledgeStore) -> None:
    org = _org()
    alice = who("alice", "learner", org)
    viewer = who("vic", "viewer", org)
    with pytest.raises(KnowledgeError, match="kb:upload"):
        await store.upload(new_upload("t", "b", viewer), scope_for(viewer, POLICY))
    with pytest.raises(KnowledgeError, match="belongs to the user"):
        await store.upload(
            new_upload("t", "b", alice), scope_for(who("bob", "learner", org), POLICY)
        )
    shared = Document(
        doc_id="upload-made-up", title="t", body="b", access_level="public", tenant_id=org
    )
    with pytest.raises(KnowledgeError, match="new_upload"):
        await store.upload(shared, scope_for(alice, POLICY))


async def test_upload_limit(store: KnowledgeStore) -> None:
    org = _org()
    alice = who("alice", "learner", org)
    for n in range(MAX_UPLOADS_PER_USER):
        await put(store, alice, title=f"Notes {n}")
    with pytest.raises(KnowledgeError, match="upload limit"):
        await put(store, alice)
    assert await put(store, who("bob", "learner", org)), "the limit is per user"


async def test_shared_documents_cannot_pose_as_uploads(store: KnowledgeStore) -> None:
    admin = who("dana", "admin", _org())
    scope = scope_for(admin, POLICY)
    for doc in (
        Document(
            doc_id="upload-fake",
            title="t",
            body="b",
            access_level="public",
            tenant_id=scope.tenant_id,
        ),
        Document(
            doc_id="fake",
            title="t",
            body="b",
            access_level="public",
            tenant_id=scope.tenant_id,
            private=True,
        ),
    ):
        with pytest.raises(KnowledgeError, match="cannot be private"):
            await store.ingest(doc, scope)


# ---------------------------------------------------------------------- the agents


async def test_agents_search_only_your_own_uploads(settings: Settings) -> None:
    store = MemoryKnowledgeStore.seeded(POLICY)
    alice, bob = who("alice", "learner", None), who("bob", "learner", None)
    doc_id = await put(store, alice)
    service = ResearchService(settings, persist=False, knowledge=store)
    request = ResearchRequest(
        query="What do my course pricing negotiation notes say about the discount?",
        workflow="routing",
    )
    mine = await service.run(request, principal=alice)
    theirs = await service.run(request, principal=bob)
    urls = lambda outcome: {e.url for e in outcome.evidence}  # noqa: E731
    assert any(u.startswith(f"kb://{doc_id}#") for u in urls(mine)), mine.message
    assert not any(doc_id in u for u in urls(theirs))


# --------------------------------------------------------------------------- API


def headers(role: str, user: str, **claims: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token(role=role, sub=user, **claims)}"}


@pytest.fixture
def kb_client(settings: Settings, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    import research_assistant.api as api

    settings.clerk_jwt_key = PUBLIC
    settings.clerk_authorized_parties = (UI,)
    settings.rate_limit_per_minute = 100
    monkeypatch.setattr(api, "get_settings", lambda: settings)
    with TestClient(api.app) as c:
        yield c


def test_api_upload_search_list_delete(kb_client: TestClient) -> None:
    alice, bob = headers("learner", "alice"), headers("learner", "bob")
    admin = headers("admin", "dana")
    r = kb_client.post(
        "/api/kb/uploads", json={"title": NOTES_TITLE, "body": NOTES_BODY}, headers=alice
    )
    assert r.status_code == 201, r.text
    doc_id = r.json()["doc_id"]
    assert r.json()["private"] is True and doc_id.startswith("upload-")

    search = {"query": NOTES_QUERY, "k": 10}

    def hits(h: dict[str, str]) -> set[str]:
        return {
            x["doc_id"]
            for x in kb_client.post("/api/kb/search", json=search, headers=h).json()["hits"]
        }

    assert doc_id in hits(alice)
    assert doc_id not in hits(bob)
    assert doc_id not in hits(admin), "admins moderate uploads, they do not read them"

    assert [
        u["doc_id"] for u in kb_client.get("/api/kb/uploads", headers=alice).json()["uploads"]
    ] == [doc_id]
    assert kb_client.get("/api/kb/uploads", headers=bob).json()["uploads"] == []
    assert kb_client.get("/api/kb/uploads/all", headers=alice).status_code == 403
    every = kb_client.get("/api/kb/uploads/all", headers=admin).json()
    assert every["tenant_id"] == "default"
    assert [(u["doc_id"], u["owner_id"]) for u in every["uploads"]] == [(doc_id, "alice")]

    assert kb_client.delete(f"/api/kb/uploads/{doc_id}", headers=bob).status_code == 404
    assert kb_client.delete(f"/api/kb/uploads/{doc_id}", headers=admin).status_code == 204
    assert doc_id not in hits(alice)
    assert kb_client.delete(f"/api/kb/uploads/{doc_id}", headers=alice).status_code == 404


def test_api_upload_refuses_scope_fields(kb_client: TestClient) -> None:
    alice = headers("learner", "alice")
    base = {"title": NOTES_TITLE, "body": NOTES_BODY}
    for extra in ({"private": False}, {"doc_id": "upload-mine"}, {"owner_id": "bob"}):
        r = kb_client.post("/api/kb/uploads", json=base | extra, headers=alice)
        assert r.status_code == 422, extra
    viewer = kb_client.post("/api/kb/uploads", json=base, headers=headers("viewer", "vic"))
    assert viewer.status_code == 403 and "kb:upload" in viewer.json()["detail"]


def test_api_shared_documents_cannot_use_upload_ids(kb_client: TestClient) -> None:
    new = {
        "doc_id": "upload-x",
        "title": "Runbook",
        "body": "Restart it.",
        "access_level": "public",
    }
    r = kb_client.post("/api/kb/documents", json=new, headers=headers("admin", "dana"))
    assert r.status_code == 422


# ------------------------------------------------------------ Postgres-only checks


@needs_postgres
async def test_rls_hides_uploads_without_a_user() -> None:
    """A query that sets a full scope but no app.user_id sees no private rows."""
    import psycopg

    assert TEST_DSN
    org = _org()
    pg = PostgresKnowledgeStore(TEST_DSN, POLICY)
    await put(pg, who("alice", "learner", org))
    with psycopg.connect(TEST_DSN) as conn, conn.cursor() as cur:
        cur.execute("SELECT set_config('app.tenant_id', %s, true)", (org,))
        cur.execute("SELECT set_config('app.clearance', '2', true)")
        cur.execute("SELECT set_config('app.roles', 'admin,approver,analyst,learner,viewer', true)")
        cur.execute("SELECT count(*) FROM kb_chunks WHERE private")
        assert cur.fetchone() == (0,), "no user, no uploads"
        cur.execute("SELECT set_config('app.user_id', 'alice', true)")
        cur.execute("SELECT count(*) FROM kb_chunks WHERE private")
        row = cur.fetchone()
        assert row is not None and row[0] > 0


@needs_postgres
async def test_rls_refuses_an_upload_for_someone_else() -> None:
    """Even if the app code were wrong, the database will not store an upload as another user."""
    import psycopg

    assert TEST_DSN
    org = _org()
    with psycopg.connect(TEST_DSN) as conn, conn.cursor() as cur:
        for name, value in (
            ("app.tenant_id", org),
            ("app.clearance", "0"),
            ("app.roles", "learner,viewer"),
            ("app.user_id", "alice"),
            ("app.can_upload", "on"),
        ):
            cur.execute("SELECT set_config(%s, %s, true)", (name, value))
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            cur.execute(
                "INSERT INTO kb_chunks (chunk_id, doc_id, tenant_id, access_level, allowed_roles,"
                " owner_id, source, title, body, embedding, private) VALUES ('c1', 'upload-x', %s,"
                " 0, '{}', 'bob', 'upload', 't', 'b', %s::vector, true)",
                (org, "[" + ",".join(["0"] * 256) + "]"),
            )
