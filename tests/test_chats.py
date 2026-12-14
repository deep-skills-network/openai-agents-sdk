"""Saved chats per user (plan step 4b, ADR-0011, docs/saved-chats.md).

The same expectations run against both stores:
- memory: always (no database needed)
- postgres: when RA_TEST_DATABASE_URL points at the app role (ra_app) of a database that has
  infra/db/002_chats.sql applied. CI starts one in the `postgres` job.
"""

from __future__ import annotations

import os
import uuid
from collections.abc import Iterator
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from research_assistant.chats import (
    DEFAULT_TITLE,
    ChatError,
    ChatStore,
    MemoryChatStore,
    NewMessage,
    Owner,
    PostgresChatStore,
    auto_title,
    clean_title,
)
from research_assistant.config import Settings
from tests.test_auth_rbac import PUBLIC, UI, bearer

TEST_DSN = os.environ.get("RA_TEST_DATABASE_URL")
TEST_ADMIN_DSN = os.environ.get("RA_TEST_DATABASE_ADMIN_URL")
needs_postgres = pytest.mark.skipif(not TEST_DSN, reason="RA_TEST_DATABASE_URL not set")
needs_admin = pytest.mark.skipif(not TEST_ADMIN_DSN, reason="RA_TEST_DATABASE_ADMIN_URL not set")


def owner(tenant: str = "default") -> Owner:
    """A fresh user for each test, so tests never see each other's chats in a shared database."""
    return Owner(tenant_id=tenant, user_id=f"user_{uuid.uuid4().hex[:12]}")


@pytest.fixture(params=["memory", pytest.param("postgres", marks=needs_postgres)])
async def store(request: pytest.FixtureRequest) -> ChatStore:
    if request.param == "memory":
        return MemoryChatStore()
    assert TEST_DSN
    pg = PostgresChatStore(TEST_DSN)
    await pg.verify()
    return pg


def turn(question: str = "What is row-level security?") -> list[NewMessage]:
    return [NewMessage("user", question), NewMessage("assistant", "# Report\n\nIt filters.", "r1")]


# ------------------------------------------------------------------ ownership


async def test_a_chat_is_visible_to_its_owner_only(store: ChatStore) -> None:
    alice, bob = owner(), owner()
    chat = await store.create(alice, "Alice's chat")
    assert [c.id for c in await store.list_chats(alice)] == [chat.id]
    assert await store.list_chats(bob) == []
    assert await store.get(bob, chat.id) is None
    assert await store.rename(bob, chat.id, "Mine now") is False
    assert await store.delete(bob, chat.id) is False
    assert await store.add_messages(bob, chat.id, turn()) is None
    kept = await store.get(alice, chat.id)
    assert kept is not None and kept.title == "Alice's chat" and kept.messages == []


async def test_same_user_id_in_another_tenant_is_another_owner(store: ChatStore) -> None:
    home = owner()
    away = Owner(tenant_id="org_acme", user_id=home.user_id)
    chat = await store.create(home)
    assert await store.get(away, chat.id) is None
    assert await store.list_chats(away) == []


@pytest.mark.parametrize("bad", ["", "not-a-uuid", "../etc/passwd", "1 OR 1=1"])
async def test_bad_ids_are_not_found(store: ChatStore, bad: str) -> None:
    me = owner()
    assert await store.get(me, bad) is None
    assert await store.get(me, str(uuid.uuid4())) is None
    assert await store.delete(me, bad) is False
    assert await store.add_messages(me, bad, turn()) is None


# ------------------------------------------------------------------ behaviour


async def test_messages_keep_their_order(store: ChatStore) -> None:
    me = owner()
    chat = await store.create(me)
    first = await store.add_messages(me, chat.id, turn("first question"))
    second = await store.add_messages(me, chat.id, turn("second question"))
    assert first is not None and second is not None
    assert [m.seq for m in first + second] == [1, 2, 3, 4]
    full = await store.get(me, chat.id)
    assert full is not None
    assert [(m.seq, m.role) for m in full.messages] == [
        (1, "user"),
        (2, "assistant"),
        (3, "user"),
        (4, "assistant"),
    ]
    assert full.messages[2].content == "second question"
    assert full.messages[1].run_id == "r1"


async def test_list_shows_the_most_recent_chat_first(store: ChatStore) -> None:
    me = owner()
    older = await store.create(me, "older")
    newer = await store.create(me, "newer")
    assert [c.title for c in await store.list_chats(me)] == ["newer", "older"]
    await store.add_messages(me, older.id, turn())
    assert [c.id for c in await store.list_chats(me)] == [older.id, newer.id]


async def test_delete_hides_the_chat_at_once(store: ChatStore) -> None:
    me = owner()
    chat = await store.create(me)
    await store.add_messages(me, chat.id, turn())
    assert await store.delete(me, chat.id) is True
    assert await store.get(me, chat.id) is None
    assert await store.list_chats(me) == []
    assert await store.delete(me, chat.id) is False, "deleting twice is not found"
    assert await store.add_messages(me, chat.id, turn()) is None
    assert await store.export(me) == []


async def test_export_holds_every_chat_with_its_messages(store: ChatStore) -> None:
    me = owner()
    a = await store.create(me, "a")
    await store.add_messages(me, a.id, turn())
    await store.create(me, "b")
    exported = {c.title: len(c.messages) for c in await store.export(me)}
    assert exported == {"a": 2, "b": 0}


async def test_titles_are_checked(store: ChatStore) -> None:
    me = owner()
    with pytest.raises(ChatError):
        await store.create(me, "   ")
    chat = await store.create(me, "  spaced \n  out  ")
    assert chat.title == "spaced out"
    assert len(clean_title("x" * 500)) == 200
    assert auto_title("How do I " + "filter " * 20).endswith("...")
    assert len(auto_title("How do I " + "filter " * 20)) <= 63


async def test_purge_keeps_live_and_recently_deleted_chats(store: ChatStore) -> None:
    me = owner()
    live = await store.create(me, "live")
    recent = await store.create(me, "recent")
    await store.delete(me, recent.id)
    await store.purge(retention_days=1)
    assert await store.get(me, live.id) is not None, "purge never touches a live chat"
    if isinstance(store, MemoryChatStore):
        assert recent.id in store.rows, "deleted today, kept until the retention period ends"


async def test_memory_purge_removes_old_deleted_chats() -> None:
    store = MemoryChatStore()
    me = owner()
    old = await store.create(me)
    await store.delete(me, old.id)
    store.rows[old.id].deleted_at -= timedelta(days=91)  # type: ignore[operator]
    assert await store.purge(retention_days=90) == 1
    assert old.id not in store.rows


# ---------------------------------------------------------------------------- API


@pytest.fixture
def chat_client(settings: Settings, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    import research_assistant.api as api

    settings.clerk_jwt_key = PUBLIC
    settings.clerk_authorized_parties = (UI,)
    settings.rate_limit_per_minute = 100
    monkeypatch.setattr(api, "get_settings", lambda: settings)
    with TestClient(api.app) as c:
        yield c


ALICE = bearer("learner")  # sub user_learner
BOB = bearer("analyst")  # sub user_analyst
QUESTION = {"query": "Compare agent frameworks for production", "workflow": "chain"}


def test_api_create_ask_and_reopen(chat_client: TestClient) -> None:
    r = chat_client.post("/api/chats", json={}, headers=ALICE)
    assert r.status_code == 201 and r.json()["title"] == DEFAULT_TITLE
    chat_id = r.json()["id"]

    r = chat_client.post(f"/api/chats/{chat_id}/messages", json=QUESTION, headers=ALICE)
    assert r.status_code == 201, r.text
    assert [m["role"] for m in r.json()["messages"]] == ["user", "assistant"]
    assert r.json()["messages"][1]["run_id"]

    chat = chat_client.get(f"/api/chats/{chat_id}", headers=ALICE).json()
    assert chat["title"] == "Compare agent frameworks for production", "titled from question"
    assert chat["messages"][0]["content"] == QUESTION["query"]
    listed = chat_client.get("/api/chats", headers=ALICE).json()
    assert chat_id in {c["id"] for c in listed["chats"]} and listed["backend"] == "memory"


def test_api_another_users_chat_is_404_not_403(chat_client: TestClient) -> None:
    chat_id = chat_client.post("/api/chats", json={"title": "private"}, headers=ALICE).json()["id"]
    calls = [
        ("get", f"/api/chats/{chat_id}", None),
        ("patch", f"/api/chats/{chat_id}", {"title": "taken"}),
        ("delete", f"/api/chats/{chat_id}", None),
        ("post", f"/api/chats/{chat_id}/messages", QUESTION),
    ]
    other_tenant = bearer("learner", org_id="org_acme")  # same user id, other organization
    for headers in (BOB, other_tenant):
        for method, path, body in calls:
            r = chat_client.request(method, path, json=body, headers=headers)
            assert r.status_code == 404 and r.json()["detail"] == "Chat not found.", path
    assert chat_client.get(f"/api/chats/{chat_id}", headers=ALICE).json()["title"] == "private"
    assert chat_id not in {
        c["id"] for c in chat_client.get("/api/chats", headers=BOB).json()["chats"]
    }


def test_api_owner_comes_from_the_token_not_the_body(chat_client: TestClient) -> None:
    r = chat_client.post("/api/chats", json={"user_id": "user_analyst"}, headers=ALICE)
    assert r.status_code == 422, "owner fields in the body are refused, not trusted"
    r = chat_client.post("/api/chats/x/messages", json={**QUESTION, "chat_id": "y"}, headers=ALICE)
    assert r.status_code == 422


def test_api_rename_delete_and_export(chat_client: TestClient) -> None:
    keep = chat_client.post("/api/chats", json={"title": "keep"}, headers=ALICE).json()["id"]
    drop = chat_client.post("/api/chats", json={"title": "drop"}, headers=ALICE).json()["id"]
    r = chat_client.patch(f"/api/chats/{keep}", json={"title": "kept"}, headers=ALICE)
    assert r.status_code == 200 and r.json()["title"] == "kept"
    assert (
        chat_client.patch(f"/api/chats/{keep}", json={"title": ""}, headers=ALICE).status_code
        == 422
    )
    assert chat_client.delete(f"/api/chats/{drop}", headers=ALICE).status_code == 204
    assert chat_client.get(f"/api/chats/{drop}", headers=ALICE).status_code == 404

    chat_client.post("/api/chats", json={"title": "bob's"}, headers=BOB)
    export = chat_client.get("/api/chats/export", headers=ALICE).json()
    titles = {c["title"] for c in export["chats"]}
    assert export["user_id"] == "user_learner" and "kept" in titles
    assert "drop" not in titles and "bob's" not in titles


def test_api_viewer_can_read_but_not_write(chat_client: TestClient) -> None:
    viewer = bearer("viewer")
    assert chat_client.get("/api/chats", headers=viewer).status_code == 200
    r = chat_client.post("/api/chats", json={}, headers=viewer)
    assert r.status_code == 403 and "chats:write:own" in r.json()["detail"]


# ------------------------------------------------------- Postgres-only safety checks


@needs_postgres
@needs_admin
async def test_store_refuses_a_role_that_bypasses_rls() -> None:
    assert TEST_ADMIN_DSN
    with pytest.raises(ChatError, match="row-level security would not apply"):
        await PostgresChatStore(TEST_ADMIN_DSN).verify()


@needs_postgres
async def test_rls_hides_other_owners_rows_from_raw_sql() -> None:
    """A query that forgets the owner filter still sees only the caller's rows."""
    import psycopg

    assert TEST_DSN
    store = PostgresChatStore(TEST_DSN)
    alice, bob = owner(), owner()
    chat = await store.create(alice, "alice only")
    await store.add_messages(alice, chat.id, turn())
    with psycopg.connect(TEST_DSN) as conn, conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM chat_conversations WHERE id = %s", (chat.id,))
        assert cur.fetchone() == (0,), "no owner set: no rows, not all rows"
        cur.execute("SELECT set_config('app.tenant_id', 'default', true)")
        cur.execute("SELECT set_config('app.user_id', %s, true)", (bob.user_id,))
        cur.execute("SELECT count(*) FROM chat_conversations WHERE id = %s", (chat.id,))
        assert cur.fetchone() == (0,)
        cur.execute("SELECT count(*) FROM chat_messages WHERE conversation_id = %s", (chat.id,))
        assert cur.fetchone() == (0,)
        cur.execute("SELECT set_config('app.user_id', %s, true)", (alice.user_id,))
        cur.execute("SELECT count(*) FROM chat_messages WHERE conversation_id = %s", (chat.id,))
        assert cur.fetchone() == (2,)


@needs_postgres
async def test_rls_refuses_writing_into_someone_elses_chat() -> None:
    import psycopg

    assert TEST_DSN
    alice, bob = owner(), owner()
    chat = await PostgresChatStore(TEST_DSN).create(alice)
    with psycopg.connect(TEST_DSN) as conn, conn.cursor() as cur:
        cur.execute("SELECT set_config('app.tenant_id', 'default', true)")
        cur.execute("SELECT set_config('app.user_id', %s, true)", (bob.user_id,))
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            # Bob claims to be Alice in the row itself: the policy checks the session instead.
            cur.execute(
                "INSERT INTO chat_messages"
                " (conversation_id, seq, tenant_id, user_id, role, content)"
                " VALUES (%s, 1, 'default', %s, 'user', 'hi')",
                (chat.id, alice.user_id),
            )
    with psycopg.connect(TEST_DSN) as conn, conn.cursor() as cur:
        cur.execute("SELECT set_config('app.tenant_id', 'default', true)")
        cur.execute("SELECT set_config('app.user_id', %s, true)", (bob.user_id,))
        with pytest.raises(psycopg.errors.ForeignKeyViolation):
            # Bob writes as himself into Alice's chat: the chat is not his.
            cur.execute(
                "INSERT INTO chat_messages"
                " (conversation_id, seq, tenant_id, user_id, role, content)"
                " VALUES (%s, 1, 'default', %s, 'user', 'hi')",
                (chat.id, bob.user_id),
            )


@needs_postgres
@needs_admin
async def test_purge_removes_only_old_deleted_chats() -> None:
    import psycopg

    assert TEST_DSN and TEST_ADMIN_DSN
    store = PostgresChatStore(TEST_DSN)
    me = owner()
    old = await store.create(me, "old")
    recent = await store.create(me, "recent")
    live = await store.create(me, "live")
    await store.add_messages(me, old.id, turn())
    await store.delete(me, old.id)
    await store.delete(me, recent.id)
    with psycopg.connect(TEST_ADMIN_DSN) as conn, conn.cursor() as cur:
        cur.execute(
            "UPDATE chat_conversations SET deleted_at = now() - interval '91 days' WHERE id = %s",
            (old.id,),
        )
    assert await store.purge(retention_days=90) >= 1
    with psycopg.connect(TEST_ADMIN_DSN) as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT title FROM chat_conversations WHERE id = ANY(%s) ORDER BY title",
            ([old.id, recent.id, live.id],),
        )
        assert [r[0] for r in cur.fetchall()] == ["live", "recent"]
        cur.execute("SELECT count(*) FROM chat_messages WHERE conversation_id = %s", (old.id,))
        assert cur.fetchone() == (0,), "messages go with their chat"
