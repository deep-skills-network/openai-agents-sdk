"""Saved chats per user (plan step 4b, ADR-0011).

A chat is a titled list of messages: each question a user asks and the report that came back.
Every chat belongs to one user in one tenant (`Owner`, built from the verified Principal, never
from the request), and every read or write names that owner:

- Another user's chat id behaves exactly like an id that does not exist: `None` here, `404` in
  the API. A `403` would confirm the chat exists.
- Ids are random UUIDs. Anything that is not a UUID is "not found" too, not an error.
- Delete is soft (`deleted_at`): the chat disappears at once for its owner, and `purge()`
  removes it for good after the retention period (`RA_CHAT_RETENTION_DAYS`).
- Only the question and the final report are stored. Raw tool output and fetched pages are
  not, and saved messages are not sent back to the model yet: chat history is memory, and
  memory is an injection channel (docs/saved-chats.md).

Two stores, one rule:
- `MemoryChatStore`: in-process, lost on restart. No database needed.
- `PostgresChatStore`: tables and row-level security in `infra/db/002_chats.sql`. Each request
  sets `app.tenant_id` and `app.user_id` with `set_config(..., true)`; the policies hide every
  row that is not the caller's, so a query that forgets the owner still leaks nothing.
"""

from __future__ import annotations

import asyncio
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any, Literal, Protocol

from research_assistant import db
from research_assistant.knowledge import DEFAULT_TENANT
from research_assistant.policy import Principal

DEFAULT_TITLE = "New chat"
TITLE_MAX = 200
AUTO_TITLE_CHARS = 60
MESSAGE_MAX_CHARS = 100_000  # a long report fits; anything bigger is cut, not refused
SCHEMA_FILE = "infra/db/002_chats.sql"

Role = Literal["user", "assistant"]


class ChatError(ValueError):
    """Bad input to a chat store (title, message) or an unsafe database role."""


@dataclass(frozen=True)
class Owner:
    tenant_id: str
    user_id: str


def owner_for(principal: Principal) -> Owner:
    """The only way an owner is made: from the verified principal."""
    return Owner(tenant_id=principal.org_id or DEFAULT_TENANT, user_id=principal.user_id)


@dataclass
class Message:
    seq: int
    role: Role
    content: str
    run_id: str | None
    created_at: datetime

    def public(self) -> dict[str, Any]:
        return {
            "seq": self.seq,
            "role": self.role,
            "content": self.content,
            "run_id": self.run_id,
            "created_at": self.created_at.isoformat(),
        }


@dataclass
class Conversation:
    id: str
    title: str
    created_at: datetime
    updated_at: datetime
    messages: list[Message] = field(default_factory=list)

    def public(self, *, with_messages: bool = False) -> dict[str, Any]:
        out: dict[str, Any] = {
            "id": self.id,
            "title": self.title,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
        }
        if with_messages:
            out["messages"] = [m.public() for m in self.messages]
        return out


@dataclass(frozen=True)
class NewMessage:
    role: Role
    content: str
    run_id: str | None = None


def parse_chat_id(chat_id: str) -> str | None:
    """A canonical UUID string, or None for anything else (treated as not found)."""
    try:
        return str(uuid.UUID(chat_id))
    except (ValueError, TypeError, AttributeError):
        return None


def clean_title(title: str) -> str:
    title = " ".join(title.split())
    if not title:
        raise ChatError("a chat title cannot be empty")
    return title[:TITLE_MAX]


def auto_title(question: str) -> str:
    """A title from the first question, cut at a word boundary."""
    text = " ".join(question.split())
    if len(text) <= AUTO_TITLE_CHARS:
        return text or DEFAULT_TITLE
    cut = text[:AUTO_TITLE_CHARS].rsplit(" ", 1)[0]
    return (cut or text[:AUTO_TITLE_CHARS]) + "..."


def _clip(content: str) -> str:
    return content if len(content) <= MESSAGE_MAX_CHARS else content[:MESSAGE_MAX_CHARS]


def _now() -> datetime:
    return datetime.now(UTC)


class ChatStore(Protocol):
    backend: str

    async def create(self, owner: Owner, title: str = DEFAULT_TITLE) -> Conversation: ...

    async def list_chats(self, owner: Owner, limit: int = 50) -> list[Conversation]: ...

    async def get(self, owner: Owner, chat_id: str) -> Conversation | None: ...

    async def rename(self, owner: Owner, chat_id: str, title: str) -> bool: ...

    async def delete(self, owner: Owner, chat_id: str) -> bool: ...

    async def add_messages(
        self, owner: Owner, chat_id: str, messages: list[NewMessage]
    ) -> list[Message] | None: ...

    async def export(self, owner: Owner) -> list[Conversation]: ...

    async def purge(self, retention_days: int) -> int: ...


@dataclass
class _Row:
    owner: Owner
    conversation: Conversation
    deleted_at: datetime | None = None


class MemoryChatStore:
    """The same rule as the database policies, in Python. Per process; lost on restart."""

    backend = "memory"

    def __init__(self) -> None:
        self.rows: dict[str, _Row] = {}
        self._last = datetime.min.replace(tzinfo=UTC)

    def _tick(self) -> datetime:
        """Now, but always later than the last time handed out: some clocks (Windows) are
        coarse, and two chats made in the same tick would otherwise sort at random."""
        self._last = max(_now(), self._last + timedelta(microseconds=1))
        return self._last

    def _mine(self, owner: Owner, chat_id: str) -> _Row | None:
        key = parse_chat_id(chat_id)
        row = self.rows.get(key) if key else None
        if row is None or row.owner != owner or row.deleted_at is not None:
            return None  # someone else's, deleted, or never existed: all look the same
        return row

    async def create(self, owner: Owner, title: str = DEFAULT_TITLE) -> Conversation:
        now = self._tick()
        conv = Conversation(str(uuid.uuid4()), clean_title(title), now, now)
        self.rows[conv.id] = _Row(owner, conv)
        return Conversation(conv.id, conv.title, now, now)

    async def list_chats(self, owner: Owner, limit: int = 50) -> list[Conversation]:
        mine = [
            r.conversation for r in self.rows.values() if r.owner == owner and r.deleted_at is None
        ]
        mine.sort(key=lambda c: c.updated_at, reverse=True)
        return [Conversation(c.id, c.title, c.created_at, c.updated_at) for c in mine[:limit]]

    async def get(self, owner: Owner, chat_id: str) -> Conversation | None:
        row = self._mine(owner, chat_id)
        if row is None:
            return None
        c = row.conversation
        return Conversation(c.id, c.title, c.created_at, c.updated_at, list(c.messages))

    async def rename(self, owner: Owner, chat_id: str, title: str) -> bool:
        title = clean_title(title)
        row = self._mine(owner, chat_id)
        if row is None:
            return False
        row.conversation.title = title
        row.conversation.updated_at = self._tick()
        return True

    async def delete(self, owner: Owner, chat_id: str) -> bool:
        row = self._mine(owner, chat_id)
        if row is None:
            return False
        row.deleted_at = self._tick()
        return True

    async def add_messages(
        self, owner: Owner, chat_id: str, messages: list[NewMessage]
    ) -> list[Message] | None:
        row = self._mine(owner, chat_id)
        if row is None:
            return None
        conv = row.conversation
        now = self._tick()
        added = [
            Message(len(conv.messages) + i + 1, m.role, _clip(m.content), m.run_id, now)
            for i, m in enumerate(messages)
        ]
        conv.messages.extend(added)
        conv.updated_at = now
        return added

    async def export(self, owner: Owner) -> list[Conversation]:
        out = []
        for c in await self.list_chats(owner, limit=10_000):
            full = await self.get(owner, c.id)
            if full is not None:
                out.append(full)
        return out

    async def purge(self, retention_days: int) -> int:
        cutoff = _now() - timedelta(days=max(1, retention_days))
        old = [k for k, r in self.rows.items() if r.deleted_at and r.deleted_at < cutoff]
        for key in old:
            del self.rows[key]
        return len(old)


class PostgresChatStore:
    """Postgres with row-level security (`infra/db/002_chats.sql`). Connects as ra_app;
    `verify()` refuses a role that would bypass the policies.

    The owner is in the queries too (`WHERE tenant_id = ... AND user_id = ...`), so the
    indexes are used; the policies make sure a query that forgets it still leaks nothing.
    """

    backend = "postgres"

    def __init__(self, dsn: str) -> None:
        self.dsn = dsn

    def _tx(self) -> Any:
        return db.connect(self.dsn)

    @staticmethod
    def _as(cur: Any, owner: Owner) -> None:
        db.set_local(cur, (("app.tenant_id", owner.tenant_id), ("app.user_id", owner.user_id)))

    def _verify(self) -> None:
        try:
            db.check_app_role(self.dsn, "chat_conversations", SCHEMA_FILE)
        except db.DatabaseRoleError as exc:
            raise ChatError(str(exc)) from None

    async def verify(self) -> None:
        await asyncio.to_thread(self._verify)

    @staticmethod
    def _conv(row: Any) -> Conversation:
        return Conversation(row[0], row[1], row[2], row[3])

    def _create(self, owner: Owner, title: str) -> Conversation:
        with self._tx() as conn, conn.cursor() as cur:
            self._as(cur, owner)
            cur.execute(
                "INSERT INTO chat_conversations (id, tenant_id, user_id, title)"
                " VALUES (%s, %s, %s, %s) RETURNING id::text, title, created_at, updated_at",
                (str(uuid.uuid4()), owner.tenant_id, owner.user_id, title),
            )
            return self._conv(cur.fetchone())

    async def create(self, owner: Owner, title: str = DEFAULT_TITLE) -> Conversation:
        return await asyncio.to_thread(self._create, owner, clean_title(title))

    def _list(self, owner: Owner, limit: int) -> list[Conversation]:
        with self._tx() as conn, conn.cursor() as cur:
            self._as(cur, owner)
            cur.execute(
                "SELECT id::text, title, created_at, updated_at FROM chat_conversations"
                " WHERE tenant_id = %s AND user_id = %s AND deleted_at IS NULL"
                " ORDER BY updated_at DESC LIMIT %s",
                (owner.tenant_id, owner.user_id, limit),
            )
            return [self._conv(r) for r in cur.fetchall()]

    async def list_chats(self, owner: Owner, limit: int = 50) -> list[Conversation]:
        return await asyncio.to_thread(self._list, owner, limit)

    def _get(self, owner: Owner, chat_id: str) -> Conversation | None:
        with self._tx() as conn, conn.cursor() as cur:
            self._as(cur, owner)
            cur.execute(
                "SELECT id::text, title, created_at, updated_at FROM chat_conversations"
                " WHERE id = %s AND tenant_id = %s AND user_id = %s AND deleted_at IS NULL",
                (chat_id, owner.tenant_id, owner.user_id),
            )
            row = cur.fetchone()
            if row is None:
                return None
            conv = self._conv(row)
            cur.execute(
                "SELECT seq, role, content, run_id, created_at FROM chat_messages"
                " WHERE conversation_id = %s ORDER BY seq",
                (chat_id,),
            )
            conv.messages = [Message(*r) for r in cur.fetchall()]
            return conv

    async def get(self, owner: Owner, chat_id: str) -> Conversation | None:
        key = parse_chat_id(chat_id)
        return await asyncio.to_thread(self._get, owner, key) if key else None

    def _touch(self, cur: Any, owner: Owner, chat_id: str, title: str | None = None) -> bool:
        """Bump updated_at (and maybe the title) of a live chat of the owner's. Also locks
        the row, so two messages sent at once get different sequence numbers."""
        cur.execute(
            "UPDATE chat_conversations SET updated_at = now(), title = coalesce(%s, title)"
            " WHERE id = %s AND tenant_id = %s AND user_id = %s AND deleted_at IS NULL",
            (title, chat_id, owner.tenant_id, owner.user_id),
        )
        return bool(cur.rowcount == 1)

    def _rename(self, owner: Owner, chat_id: str, title: str) -> bool:
        with self._tx() as conn, conn.cursor() as cur:
            self._as(cur, owner)
            return self._touch(cur, owner, chat_id, title)

    async def rename(self, owner: Owner, chat_id: str, title: str) -> bool:
        title = clean_title(title)
        key = parse_chat_id(chat_id)
        return await asyncio.to_thread(self._rename, owner, key, title) if key else False

    def _delete(self, owner: Owner, chat_id: str) -> bool:
        with self._tx() as conn, conn.cursor() as cur:
            self._as(cur, owner)
            cur.execute(
                "UPDATE chat_conversations SET deleted_at = now()"
                " WHERE id = %s AND tenant_id = %s AND user_id = %s AND deleted_at IS NULL",
                (chat_id, owner.tenant_id, owner.user_id),
            )
            return bool(cur.rowcount == 1)

    async def delete(self, owner: Owner, chat_id: str) -> bool:
        key = parse_chat_id(chat_id)
        return await asyncio.to_thread(self._delete, owner, key) if key else False

    def _add(self, owner: Owner, chat_id: str, messages: list[NewMessage]) -> list[Message] | None:
        with self._tx() as conn, conn.cursor() as cur:
            self._as(cur, owner)
            if not self._touch(cur, owner, chat_id):
                return None
            cur.execute(
                "SELECT coalesce(max(seq), 0) FROM chat_messages WHERE conversation_id = %s",
                (chat_id,),
            )
            last = cur.fetchone()[0]
            added = []
            for i, m in enumerate(messages, start=1):
                cur.execute(
                    "INSERT INTO chat_messages"
                    " (conversation_id, seq, tenant_id, user_id, role, content, run_id)"
                    " VALUES (%s, %s, %s, %s, %s, %s, %s)"
                    " RETURNING seq, role, content, run_id, created_at",
                    (
                        chat_id,
                        last + i,
                        owner.tenant_id,
                        owner.user_id,
                        m.role,
                        _clip(m.content),
                        m.run_id,
                    ),
                )
                added.append(Message(*cur.fetchone()))
            return added

    async def add_messages(
        self, owner: Owner, chat_id: str, messages: list[NewMessage]
    ) -> list[Message] | None:
        key = parse_chat_id(chat_id)
        return await asyncio.to_thread(self._add, owner, key, messages) if key else None

    async def export(self, owner: Owner) -> list[Conversation]:
        out = []
        for c in await self.list_chats(owner, limit=10_000):
            full = await self.get(owner, c.id)
            if full is not None:
                out.append(full)
        return out

    def _purge(self, retention_days: int) -> int:
        with self._tx() as conn, conn.cursor() as cur:
            db.set_local(
                cur, (("app.purge", "on"), ("app.retention_days", str(max(1, retention_days))))
            )
            # No WHERE on purpose: the purge policy is the filter. It matches only chats
            # deleted longer ago than the retention period; their messages go with them.
            cur.execute("DELETE FROM chat_conversations")
            return int(cur.rowcount)

    async def purge(self, retention_days: int) -> int:
        return await asyncio.to_thread(self._purge, retention_days)


def build_chat_store(database_url: str | None) -> ChatStore:
    if database_url:
        return PostgresChatStore(database_url)
    return MemoryChatStore()
