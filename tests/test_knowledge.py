"""Knowledge base filtered by tenant, access level and role (plan step 4a, ADR-0011).

The same expectations run against both stores:
- memory: always (no database needed)
- postgres: when RA_TEST_DATABASE_URL points at the app role (ra_app) of a database that has
  infra/db/001_knowledge.sql applied. CI starts one in the `postgres` job.
"""

from __future__ import annotations

import os
from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from research_assistant.config import Settings
from research_assistant.knowledge import (
    AccessScope,
    Document,
    KnowledgeError,
    KnowledgeStore,
    MemoryKnowledgeStore,
    PostgresKnowledgeStore,
    chunk_document,
    load_fixture_documents,
    scope_for,
)
from research_assistant.policy import get_policy
from tests.test_auth_rbac import PUBLIC, UI, bearer

POLICY = get_policy()
DOCS = load_fixture_documents()
PUBLIC_DOCS = {"agent-frameworks-primer", "prompt-injection-basics", "pgvector-filtering"}
INTERNAL = {"eval-results-q4"}
APPROVERS = {"release-approval-checklist"}
CONFIDENTIAL = {"vendor-pricing-contract", "incident-review-nov-2026"}

# Who may find what. Mirrors the table in src/research_assistant/fixtures/kb/README.md.
EXPECTED: dict[tuple[str, str | None], set[str]] = {
    ("viewer", None): PUBLIC_DOCS,
    ("learner", None): PUBLIC_DOCS,
    ("analyst", None): PUBLIC_DOCS | INTERNAL,
    ("approver", None): PUBLIC_DOCS | INTERNAL | APPROVERS,
    ("admin", None): PUBLIC_DOCS | INTERNAL | APPROVERS | CONFIDENTIAL,
}
EXPECTED |= {(role, "org_acme"): {"acme-onboarding"} for role, _ in list(EXPECTED)}

TEST_DSN = os.environ.get("RA_TEST_DATABASE_URL")
TEST_ADMIN_DSN = os.environ.get("RA_TEST_DATABASE_ADMIN_URL")
needs_postgres = pytest.mark.skipif(not TEST_DSN, reason="RA_TEST_DATABASE_URL not set")


def scope(role: str, org: str | None = None) -> AccessScope:
    return scope_for(POLICY.principal(f"user_{role}", role, org_id=org), POLICY)


async def findable(store: KnowledgeStore, s: AccessScope) -> set[str]:
    """Every document the scope can reach: search for each document's own title."""
    found: set[str] = set()
    for doc in DOCS:
        found |= {h.doc_id for h in await store.search(doc.title, s, k=10)}
    return found


@pytest.fixture(params=["memory", pytest.param("postgres", marks=needs_postgres)])
async def store(request: pytest.FixtureRequest) -> KnowledgeStore:
    if request.param == "memory":
        return MemoryKnowledgeStore.seeded(POLICY)
    assert TEST_DSN
    pg = PostgresKnowledgeStore(TEST_DSN, POLICY)
    await pg.verify()
    await pg.seed(DOCS)
    return pg


# ------------------------------------------------------------------ who sees what


@pytest.mark.parametrize(("role", "org"), sorted(EXPECTED, key=str))
async def test_each_role_finds_exactly_its_documents(
    store: KnowledgeStore, role: str, org: str | None
) -> None:
    assert await findable(store, scope(role, org)) == EXPECTED[(role, org)]


async def test_filter_before_ranking(store: KnowledgeStore) -> None:
    """Rank first and filter after, and the analyst's only top-1 result would be removed.
    Filtering first lets the best *allowed* document take the place."""
    query = "release approval checklist evaluation"
    top_for_approver = await store.search(query, scope("approver"), k=1)
    assert [h.doc_id for h in top_for_approver] == ["release-approval-checklist"]
    top_for_analyst = await store.search(query, scope("analyst"), k=1)
    assert [h.doc_id for h in top_for_analyst] == ["eval-results-q4"]


async def test_inherited_roles_count(store: KnowledgeStore) -> None:
    """A document limited to approvers is readable by admins, who inherit approver."""
    assert POLICY.lineage("admin")[:2] == ("admin", "approver")
    hits = await store.search("release approval checklist", scope("admin"), k=1)
    assert hits and hits[0].doc_id == "release-approval-checklist"


async def test_no_scope_means_no_results(store: KnowledgeStore) -> None:
    """An empty scope (unknown tenant, no roles, clearance below public) finds nothing."""
    nobody = AccessScope(tenant_id="no-such-tenant", clearance=-1, roles=())
    for doc in DOCS:
        assert await store.search(doc.title, nobody, k=10) == []


# ---------------------------------------------------------------------- ingesting


def doc(**overrides: Any) -> Document:
    base: dict[str, Any] = {
        "doc_id": "new-runbook",
        "title": "On-call runbook for the research API",
        "body": "Restart the API, then check the eval gate.",
        "access_level": "internal",
    }
    return Document(**(base | overrides))


async def test_ingest_rules(store: KnowledgeStore) -> None:
    # A tenant of its own, so the shared fixtures stay as they are for the other tests.
    org = "org_ingest_test"
    with pytest.raises(KnowledgeError, match="kb:ingest"):
        await store.ingest(doc(tenant_id=org), scope("approver", org))
    admin = scope("admin", org)
    with pytest.raises(KnowledgeError, match="own tenant"):
        await store.ingest(doc(tenant_id="org_acme"), admin)
    with pytest.raises(KnowledgeError, match="unknown access level"):
        await store.ingest(doc(tenant_id=org, access_level="secret"), admin)
    assert await store.ingest(doc(tenant_id=org), admin) == 1
    assert "new-runbook" in await findable_extra(store, scope("analyst", org))
    assert "new-runbook" not in await findable_extra(store, scope("learner", org))
    assert "new-runbook" not in await findable_extra(store, scope("admin")), "other tenant"


async def findable_extra(store: KnowledgeStore, s: AccessScope) -> set[str]:
    return {h.doc_id for h in await store.search("on-call runbook research API", s, k=10)}


def test_metadata_is_checked() -> None:
    with pytest.raises(KnowledgeError, match="unknown roles"):
        chunk_document(doc(allowed_roles=("superuser",)), POLICY)
    long_doc = doc(body="\n\n".join(["word " * 200] * 4))
    chunks = chunk_document(long_doc, POLICY)
    assert len(chunks) > 1
    assert {(c.tenant_id, c.level) for c in chunks} == {("default", 1)}, "metadata on every chunk"


def test_fixture_table_matches_the_files() -> None:
    every = set().union(*EXPECTED.values())
    assert every == {d.doc_id for d in DOCS}
    assert all("skillup-branding" not in d.body for d in DOCS), "course footer is not content"


# ---------------------------------------------------------------------------- API


@pytest.fixture
def kb_client(settings: Settings, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    import research_assistant.api as api

    settings.clerk_jwt_key = PUBLIC
    settings.clerk_authorized_parties = (UI,)
    settings.rate_limit_per_minute = 100
    monkeypatch.setattr(api, "get_settings", lambda: settings)
    with TestClient(api.app) as c:
        yield c


def test_api_search_uses_the_token_not_the_body(kb_client: TestClient) -> None:
    query = {"query": "model api pricing contract", "k": 10}
    learner = kb_client.post("/api/kb/search", json=query, headers=bearer("learner")).json()
    assert learner["scope"] == {
        "tenant_id": "default",
        "clearance": "public",
        "roles": [
            "learner",
            "viewer",
        ],
    }
    assert CONFIDENTIAL.isdisjoint(h["doc_id"] for h in learner["hits"])

    admin = kb_client.post("/api/kb/search", json=query, headers=bearer("admin")).json()
    assert admin["hits"][0]["doc_id"] == "vendor-pricing-contract"

    sneaky = {**query, "access_level": "confidential", "tenant_id": "org_acme"}
    r = kb_client.post("/api/kb/search", json=sneaky, headers=bearer("learner"))
    assert r.status_code == 422, "scope fields in the body are refused, not trusted"


def test_api_tenant_comes_from_the_organization(kb_client: TestClient) -> None:
    body = {"query": "acme onboarding notes", "k": 10}
    outside = kb_client.post("/api/kb/search", json=body, headers=bearer("admin")).json()
    assert all(h["doc_id"] != "acme-onboarding" for h in outside["hits"])
    inside = kb_client.post(
        "/api/kb/search", json=body, headers=bearer("viewer", org_id="org_acme")
    ).json()
    assert [h["doc_id"] for h in inside["hits"]] == ["acme-onboarding"]


def test_api_add_document(kb_client: TestClient) -> None:
    new = {
        "doc_id": "new-runbook",
        "title": "On-call runbook for the research API",
        "body": "Restart the API, then check the eval gate.",
        "access_level": "internal",
    }
    r = kb_client.post("/api/kb/documents", json=new, headers=bearer("approver"))
    assert r.status_code == 403 and "kb:ingest" in r.json()["detail"]
    r = kb_client.post(
        "/api/kb/documents", json={**new, "tenant_id": "org_acme"}, headers=bearer("admin")
    )
    assert r.status_code == 422, "the tenant comes from the token"
    r = kb_client.post("/api/kb/documents", json=new, headers=bearer("admin"))
    assert r.status_code == 201 and r.json()["tenant_id"] == "default"
    search = {"query": "on-call runbook", "k": 10}
    analyst = kb_client.post("/api/kb/search", json=search, headers=bearer("analyst")).json()
    viewer = kb_client.post("/api/kb/search", json=search, headers=bearer("viewer")).json()
    assert "new-runbook" in {h["doc_id"] for h in analyst["hits"]}
    assert "new-runbook" not in {h["doc_id"] for h in viewer["hits"]}


# ------------------------------------------------------- Postgres-only safety checks


@needs_postgres
@pytest.mark.skipif(not TEST_ADMIN_DSN, reason="RA_TEST_DATABASE_ADMIN_URL not set")
async def test_store_refuses_a_role_that_bypasses_rls() -> None:
    assert TEST_ADMIN_DSN
    with pytest.raises(KnowledgeError, match="row-level security would not apply"):
        await PostgresKnowledgeStore(TEST_ADMIN_DSN, POLICY).verify()


@needs_postgres
async def test_rls_returns_nothing_without_a_scope() -> None:
    """A query that forgets to set the scope gets no rows, not all rows."""
    import psycopg

    assert TEST_DSN
    await PostgresKnowledgeStore(TEST_DSN, POLICY).seed(DOCS)
    with psycopg.connect(TEST_DSN) as conn, conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM kb_chunks")
        assert cur.fetchone() == (0,)
        cur.execute("SELECT set_config('app.tenant_id', 'default', true)")
        cur.execute("SELECT count(*) FROM kb_chunks")
        assert cur.fetchone() == (0,), "a tenant alone is not enough: clearance is unset"
        cur.execute("SELECT set_config('app.clearance', '2', true)")
        cur.execute("SELECT count(*) FROM kb_chunks WHERE cardinality(allowed_roles) > 0")
        assert cur.fetchone() == (0,), "role-limited rows need app.roles"
        cur.execute("SELECT count(*) FROM kb_chunks")
        visible = cur.fetchone()
        assert visible is not None and visible[0] > 0
