"""Knowledge base search that only returns what the caller may read (plan step 4a, ADR-0011).

Every chunk carries metadata: `tenant_id`, `access_level` (public < internal < confidential,
from policy/rbac.yaml), `allowed_roles` (empty means any role), `owner_id` and `private`. A
private chunk is a user's own upload (step 5b): only its owner finds it. A search takes an
`AccessScope` built from the verified Principal, never from the request body or the model, and
the store applies it *before* ranking (pre-filtering). Ranking first and filtering after would
let a forbidden document push allowed ones out of the top k, and would leak through scores.

Two stores, one rule:
- `MemoryKnowledgeStore`: in-process, seeded from `fixtures/kb/`. No database needed.
- `PostgresKnowledgeStore`: Postgres + pgvector (Neon free plan in production). The rule lives
  in a row-level security policy (`infra/db/001_knowledge.sql`); each query runs in a
  transaction that sets the scope with `set_config(..., true)` (the same as `SET LOCAL`).
  With no scope set, the policy returns nothing, not everything.

Embeddings are a free, offline hashing embedder (bag of words hashed into 256 dimensions). It
matches on shared words, not meaning, which is enough to teach filtering and keeps tests
deterministic. Swapping in a real embedding model only changes `embed()` and the column width.
"""

from __future__ import annotations

import asyncio
import hashlib
import math
import re
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any, Protocol

import structlog
import yaml

from research_assistant import db
from research_assistant.policy import Policy, Principal
from research_assistant.tools.evidence import RawHit

EMBED_DIM = 256
KB_FIXTURE_DIR = Path(__file__).resolve().parent / "fixtures" / "kb"
DEFAULT_TENANT = "default"  # users with no Clerk organization
UPLOAD_PREFIX = "upload-"  # document ids of private uploads; reserved, never used by shared docs
MAX_UPLOADS_PER_USER = 20
MAX_CHUNK_CHARS = 1_200
BRANDING_MARK = "<!-- skillup-branding:start -->"
_WORD = re.compile(r"[a-z0-9]+")
_STOP = frozenset(
    [
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "by",
        "for",
        "from",
        "how",
        "in",
        "is",
        "it",
        "of",
        "on",
        "or",
        "that",
        "the",
        "this",
        "to",
        "was",
        "what",
        "when",
        "which",
        "who",
        "why",
        "with",
    ]
)


class KnowledgeError(ValueError):
    """A document or a store is misconfigured (bad metadata, unsafe database role)."""


# --------------------------------------------------------------------------- embedding


def tokens(text: str) -> list[str]:
    return [w for w in _WORD.findall(text.lower()) if w not in _STOP and len(w) > 1]


def embed(text: str) -> list[float]:
    """Unit-length hashed bag of words. Free, offline and deterministic."""
    vec = [0.0] * EMBED_DIM
    for word in tokens(text):
        digest = hashlib.blake2b(word.encode(), digest_size=8).digest()
        index = int.from_bytes(digest[:4], "big") % EMBED_DIM
        vec[index] += 1.0 if digest[4] & 1 else -1.0
    norm = math.sqrt(sum(v * v for v in vec))
    return [v / norm for v in vec] if norm else vec


def cosine(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b, strict=True))


# ----------------------------------------------------------------------- data shapes


@dataclass(frozen=True)
class Document:
    doc_id: str
    title: str
    body: str
    access_level: str
    tenant_id: str = DEFAULT_TENANT
    allowed_roles: tuple[str, ...] = ()
    owner_id: str = "seed"
    source: str = "fixture"
    private: bool = False  # a user's own upload: only the owner finds it


@dataclass(frozen=True)
class Chunk:
    chunk_id: str
    doc_id: str
    title: str
    text: str
    tenant_id: str
    level: int  # index into policy access_levels
    allowed_roles: tuple[str, ...]
    owner_id: str
    source: str
    embedding: list[float] = field(repr=False, compare=False)
    private: bool = False


@dataclass(frozen=True)
class AccessScope:
    """What a caller may read. Built only from a verified Principal (`scope_for`)."""

    tenant_id: str
    clearance: int  # highest access level index the caller may read
    roles: tuple[str, ...]  # the caller's role and every role it inherits
    can_ingest: bool = False
    user_id: str = ""  # finds the private uploads this user owns, and no one else's
    can_upload: bool = False
    # Set only by `moderation_scope`, for listing and deleting uploads. Never on a search
    # scope: an admin manages other users' uploads but their agents do not read them (F5).
    moderate: bool = False

    def allows(self, chunk: Chunk) -> bool:
        return (
            chunk.tenant_id == self.tenant_id
            and chunk.level <= self.clearance
            and (not chunk.allowed_roles or any(r in self.roles for r in chunk.allowed_roles))
            and (
                not chunk.private
                or (bool(self.user_id) and chunk.owner_id == self.user_id)
                or self.moderate
            )
        )

    def public(self, levels: list[str]) -> dict[str, Any]:
        return {
            "tenant_id": self.tenant_id,
            "clearance": levels[self.clearance],
            "roles": list(self.roles),
        }


@dataclass(frozen=True)
class Hit:
    chunk_id: str
    doc_id: str
    title: str
    text: str
    access_level: str
    score: float

    def public(self) -> dict[str, Any]:
        return {
            "chunk_id": self.chunk_id,
            "doc_id": self.doc_id,
            "title": self.title,
            "access_level": self.access_level,
            "score": round(self.score, 4),
            "text": self.text,
        }


@dataclass(frozen=True)
class Upload:
    """One private upload, as its owner (or a moderator) lists it."""

    doc_id: str
    title: str
    owner_id: str
    chunks: int

    def public(self) -> dict[str, Any]:
        return {
            "doc_id": self.doc_id,
            "title": self.title,
            "owner_id": self.owner_id,
            "chunks": self.chunks,
        }


def new_upload(title: str, body: str, principal: Principal) -> Document:
    """A user's upload: private to them, lowest access level, id chosen by the server."""
    return Document(
        doc_id=f"{UPLOAD_PREFIX}{uuid.uuid4().hex[:12]}",
        title=title,
        body=body,
        access_level="public",  # the owner filter does the work; any level would leak nothing
        tenant_id=principal.org_id or DEFAULT_TENANT,
        owner_id=principal.user_id,
        source="upload",
        private=True,
    )


def scope_for(principal: Principal, policy: Policy) -> AccessScope:
    """The only way to build a scope for a request: identity from the token, rules from YAML."""
    return AccessScope(
        tenant_id=principal.org_id or DEFAULT_TENANT,
        clearance=policy.spec.access_levels.index(principal.access_level),
        roles=policy.lineage(principal.role),
        can_ingest=principal.can("kb:ingest"),
        user_id=principal.user_id,
        can_upload=principal.can("kb:upload"),
    )


def moderation_scope(principal: Principal, policy: Policy) -> AccessScope:
    """For listing and deleting other users' uploads in the caller's tenant (kb:moderate).
    Never use it for a search: moderators see uploads to remove them, not to read them."""
    if not principal.can("kb:moderate"):
        raise KnowledgeError("this caller may not manage other users' uploads (kb:moderate)")
    return replace(scope_for(principal, policy), moderate=True)


def chunk_document(doc: Document, policy: Policy) -> list[Chunk]:
    """Split on blank lines into chunks of at most MAX_CHUNK_CHARS. Every chunk keeps the
    document's metadata, so no chunk can be found without its access rules."""
    levels = policy.spec.access_levels
    if doc.access_level not in levels:
        raise KnowledgeError(f"{doc.doc_id}: unknown access level {doc.access_level!r}")
    unknown = [r for r in doc.allowed_roles if r not in policy.spec.roles]
    if unknown:
        raise KnowledgeError(f"{doc.doc_id}: unknown roles {unknown}")
    if not doc.tenant_id:
        raise KnowledgeError(f"{doc.doc_id}: tenant_id is empty")
    parts: list[str] = []
    for para in (p.strip() for p in doc.body.split("\n\n")):
        if not para:
            continue
        if parts and len(parts[-1]) + len(para) + 2 <= MAX_CHUNK_CHARS:
            parts[-1] = f"{parts[-1]}\n\n{para}"
        else:
            parts.append(para[:MAX_CHUNK_CHARS])
    return [
        Chunk(
            chunk_id=f"{doc.doc_id}#{n}",
            doc_id=doc.doc_id,
            title=doc.title,
            text=text,
            tenant_id=doc.tenant_id,
            level=levels.index(doc.access_level),
            allowed_roles=tuple(doc.allowed_roles),
            owner_id=doc.owner_id,
            source=doc.source,
            embedding=embed(f"{doc.title}\n{text}"),
            private=doc.private,
        )
        for n, text in enumerate(parts, start=1)
    ]


def load_fixture_documents(directory: Path = KB_FIXTURE_DIR) -> list[Document]:
    """Markdown files with YAML front matter (see fixtures/kb/README.md)."""
    docs: list[Document] = []
    for path in sorted(directory.glob("*.md")):
        if path.name.lower() == "readme.md":
            continue
        raw = path.read_text(encoding="utf-8")
        _, sep, rest = raw.partition("---\n")
        meta_text, sep2, body = rest.partition("\n---\n")
        if not sep or not sep2:
            raise KnowledgeError(f"{path.name}: missing front matter")
        meta = yaml.safe_load(meta_text) or {}
        body = body.split(BRANDING_MARK)[0].rstrip().removesuffix("---")  # course footer
        docs.append(
            Document(
                doc_id=path.stem,
                title=str(meta["title"]),
                body=body.strip(),
                access_level=str(meta["access_level"]),
                tenant_id=str(meta.get("tenant_id", DEFAULT_TENANT)),
                allowed_roles=tuple(meta.get("allowed_roles") or ()),
                owner_id=str(meta.get("owner_id", "seed")),
                source=f"fixtures/kb/{path.name}",
            )
        )
    return docs


# ---------------------------------------------------------------------------- stores


class KnowledgeStore(Protocol):
    backend: str

    async def search(self, query: str, scope: AccessScope, k: int = 5) -> list[Hit]: ...

    async def ingest(self, doc: Document, scope: AccessScope) -> int: ...

    async def upload(self, doc: Document, scope: AccessScope) -> int: ...

    async def list_uploads(self, scope: AccessScope) -> list[Upload]: ...

    async def delete_upload(self, doc_id: str, scope: AccessScope) -> bool: ...


def _check_ingest(doc: Document, scope: AccessScope, policy: Policy) -> None:
    if doc.private or doc.doc_id.startswith(UPLOAD_PREFIX):
        raise KnowledgeError(f"shared documents cannot be private or start with {UPLOAD_PREFIX!r}")
    if not scope.can_ingest:
        raise KnowledgeError("this caller may not add documents (kb:ingest)")
    if doc.access_level not in policy.spec.access_levels:
        raise KnowledgeError(f"unknown access level {doc.access_level!r}")
    if doc.tenant_id != scope.tenant_id:
        raise KnowledgeError("documents can only be added to your own tenant")
    if policy.spec.access_levels.index(doc.access_level) > scope.clearance:
        raise KnowledgeError("you cannot add a document above your own access level")


def _check_upload(doc: Document, scope: AccessScope, existing: int) -> None:
    if not scope.can_upload:
        raise KnowledgeError("this caller may not upload documents (kb:upload)")
    if not (doc.private and doc.doc_id.startswith(UPLOAD_PREFIX) and doc.source == "upload"):
        raise KnowledgeError("an upload must be private and made with new_upload()")
    if not scope.user_id or doc.owner_id != scope.user_id:
        raise KnowledgeError("an upload belongs to the user who sends it")
    if doc.tenant_id != scope.tenant_id:
        raise KnowledgeError("documents can only be added to your own tenant")
    if existing >= MAX_UPLOADS_PER_USER:
        raise KnowledgeError(f"upload limit reached ({MAX_UPLOADS_PER_USER} per user)")


def _summarise(chunks: list[Chunk]) -> list[Upload]:
    by_doc: dict[str, list[Chunk]] = {}
    for c in chunks:
        by_doc.setdefault(c.doc_id, []).append(c)
    return [
        Upload(doc_id, cs[0].title, cs[0].owner_id, len(cs))
        for doc_id, cs in sorted(by_doc.items())
    ]


class MemoryKnowledgeStore:
    """The same rule as the database policy, in Python. Per process; resets on restart."""

    backend = "memory"

    def __init__(self, policy: Policy) -> None:
        self.policy = policy
        self.chunks: dict[tuple[str, str], Chunk] = {}  # (tenant_id, chunk_id)

    def add(self, doc: Document) -> int:
        """Trusted seeding path (fixtures). Requests go through `ingest`."""
        new = chunk_document(doc, self.policy)
        same = (doc.tenant_id, doc.doc_id)
        stale = [key for key, c in self.chunks.items() if (c.tenant_id, c.doc_id) == same]
        for key in stale:
            del self.chunks[key]
        self.chunks.update({(c.tenant_id, c.chunk_id): c for c in new})
        return len(new)

    @classmethod
    def seeded(cls, policy: Policy) -> MemoryKnowledgeStore:
        store = cls(policy)
        for doc in load_fixture_documents():
            store.add(doc)
        return store

    async def search(self, query: str, scope: AccessScope, k: int = 5) -> list[Hit]:
        scope = replace(scope, moderate=False)  # moderation never widens a search
        q = embed(query)
        visible = [c for c in self.chunks.values() if scope.allows(c)]  # filter first
        ranked = sorted(visible, key=lambda c: cosine(q, c.embedding), reverse=True)
        levels = self.policy.spec.access_levels
        return [
            Hit(c.chunk_id, c.doc_id, c.title, c.text, levels[c.level], cosine(q, c.embedding))
            for c in ranked[:k]
            if cosine(q, c.embedding) > 0
        ]

    async def ingest(self, doc: Document, scope: AccessScope) -> int:
        _check_ingest(doc, scope, self.policy)
        return self.add(doc)

    def _uploads(self, scope: AccessScope) -> list[Chunk]:
        return [c for c in self.chunks.values() if c.private and scope.allows(c)]

    async def upload(self, doc: Document, scope: AccessScope) -> int:
        own = replace(scope, moderate=False)
        _check_upload(doc, scope, len(_summarise(self._uploads(own))))
        return self.add(doc)

    async def list_uploads(self, scope: AccessScope) -> list[Upload]:
        return _summarise(self._uploads(scope))

    async def delete_upload(self, doc_id: str, scope: AccessScope) -> bool:
        """Removes every chunk, text and embedding, of an upload the scope may manage."""
        keys = [(c.tenant_id, c.chunk_id) for c in self._uploads(scope) if c.doc_id == doc_id]
        for key in keys:
            del self.chunks[key]
        return bool(keys)


def _vector_literal(vec: list[float]) -> str:
    return "[" + ",".join(f"{v:.6f}" for v in vec) + "]"


SEARCH_SQL = """
SELECT chunk_id, doc_id, title, body, access_level,
       1 - (embedding <=> %(q)s::vector) AS score
FROM kb_chunks
ORDER BY embedding <=> %(q)s::vector
LIMIT %(k)s
"""  # no WHERE on purpose: the row-level security policy is the filter (and is tested alone)


class PostgresKnowledgeStore:
    """Postgres + pgvector with row-level security. Connects as a role that is not the table
    owner, is not a superuser and has no BYPASSRLS, so the policy always applies; `verify()`
    refuses to start otherwise.

    Uses psycopg's synchronous driver in a worker thread, which also works on Windows (the
    async driver needs a selector event loop there).
    """

    backend = "postgres"

    def __init__(self, dsn: str, policy: Policy) -> None:
        self.dsn = dsn
        self.policy = policy

    def _connect(self) -> Any:
        return db.connect(self.dsn)

    @staticmethod
    def _set_scope(cur: Any, scope: AccessScope) -> None:
        # set_config(name, value, true) is SET LOCAL: it ends with the transaction, so a
        # pooled connection can never carry one user's scope into another user's query.
        db.set_local(
            cur,
            (
                ("app.tenant_id", scope.tenant_id),
                ("app.clearance", str(scope.clearance)),
                ("app.roles", ",".join(scope.roles)),
                ("app.can_ingest", "on" if scope.can_ingest else "off"),
                ("app.user_id", scope.user_id),
                ("app.can_upload", "on" if scope.can_upload else "off"),
                ("app.moderate", "on" if scope.moderate else "off"),
            ),
        )

    def _verify(self) -> None:
        try:
            db.check_app_role(self.dsn, "kb_chunks", "infra/db/001_knowledge.sql")
        except db.DatabaseRoleError as exc:
            raise KnowledgeError(str(exc)) from None
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                "SELECT 1 FROM information_schema.columns"
                " WHERE table_name = 'kb_chunks' AND column_name = 'private'"
            )
            if cur.fetchone() is None:
                raise KnowledgeError(
                    "kb_chunks has no 'private' column (step 5b): run "
                    "infra/db/001_knowledge.sql again as the database owner"
                )

    async def verify(self) -> None:
        await asyncio.to_thread(self._verify)

    def _search(self, query: str, scope: AccessScope, k: int) -> list[Hit]:
        levels = self.policy.spec.access_levels
        with self._connect() as conn, conn.cursor() as cur:  # one transaction
            self._set_scope(cur, scope)
            cur.execute("SET LOCAL hnsw.iterative_scan = relaxed_order")
            cur.execute(SEARCH_SQL, {"q": _vector_literal(embed(query)), "k": k})
            rows = cur.fetchall()
        return [
            Hit(row[0], row[1], row[2], row[3], levels[row[4]], float(row[5]))
            for row in rows
            if float(row[5]) > 0
        ]

    async def search(self, query: str, scope: AccessScope, k: int = 5) -> list[Hit]:
        scope = replace(scope, moderate=False)  # moderation never widens a search
        return await asyncio.to_thread(self._search, query, scope, k)

    def _ingest(self, doc: Document, scope: AccessScope) -> int:
        chunks = chunk_document(doc, self.policy)
        with self._connect() as conn, conn.cursor() as cur:
            self._set_scope(cur, scope)
            cur.execute("DELETE FROM kb_chunks WHERE doc_id = %s", (doc.doc_id,))
            for c in chunks:
                cur.execute(
                    "INSERT INTO kb_chunks (chunk_id, doc_id, tenant_id, access_level,"
                    " allowed_roles, owner_id, source, title, body, embedding, private)"
                    " VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s::vector, %s)",
                    (
                        c.chunk_id,
                        c.doc_id,
                        c.tenant_id,
                        c.level,
                        list(c.allowed_roles),
                        c.owner_id,
                        c.source,
                        c.title,
                        c.text,
                        _vector_literal(c.embedding),
                        c.private,
                    ),
                )
        return len(chunks)

    async def ingest(self, doc: Document, scope: AccessScope) -> int:
        _check_ingest(doc, scope, self.policy)
        return await asyncio.to_thread(self._ingest, doc, scope)

    def _list_uploads(self, scope: AccessScope) -> list[Upload]:
        with self._connect() as conn, conn.cursor() as cur:
            self._set_scope(cur, scope)
            # RLS limits the rows to the caller's own uploads (or, for a moderator, the
            # tenant's); the WHERE only drops shared documents from the list.
            cur.execute(
                "SELECT doc_id, min(title), min(owner_id), count(*) FROM kb_chunks"
                " WHERE private GROUP BY doc_id ORDER BY doc_id"
            )
            return [Upload(r[0], r[1], r[2], int(r[3])) for r in cur.fetchall()]

    async def upload(self, doc: Document, scope: AccessScope) -> int:
        own = replace(scope, moderate=False)
        existing = await asyncio.to_thread(self._list_uploads, own)
        _check_upload(doc, scope, len(existing))
        return await asyncio.to_thread(self._ingest, doc, own)

    async def list_uploads(self, scope: AccessScope) -> list[Upload]:
        return await asyncio.to_thread(self._list_uploads, scope)

    def _delete_upload(self, doc_id: str, scope: AccessScope) -> bool:
        with self._connect() as conn, conn.cursor() as cur:
            self._set_scope(cur, scope)
            cur.execute("DELETE FROM kb_chunks WHERE private AND doc_id = %s", (doc_id,))
            return bool(cur.rowcount)

    async def delete_upload(self, doc_id: str, scope: AccessScope) -> bool:
        """Removes every chunk, text and embedding, of an upload the scope may manage."""
        return await asyncio.to_thread(self._delete_upload, doc_id, scope)

    async def seed(self, docs: list[Document]) -> int:
        """Operator path (CLI): each document is written under its own tenant's scope."""
        total = 0
        top = len(self.policy.spec.access_levels) - 1
        for doc in docs:
            scope = AccessScope(doc.tenant_id, top, tuple(self.policy.roles), can_ingest=True)
            total += await asyncio.to_thread(self._ingest, doc, scope)
        return total


def build_store(database_url: str | None, policy: Policy) -> KnowledgeStore:
    if database_url:
        return PostgresKnowledgeStore(database_url, policy)
    return MemoryKnowledgeStore.seeded(policy)


# ------------------------------------------------------------------- the agents' view (step 5)

log = structlog.get_logger("research_assistant.knowledge")


@dataclass
class KnowledgeSearch:
    """The knowledge base as a search source for the agents (`search_knowledge_base`).

    The model supplies only the query. The scope comes from `scope()`, which the service binds
    to the run's verified principal, so nothing the model writes can widen it: there is no
    argument for a tenant, a level or a role (red-team case F3). Every hit is returned as
    untrusted evidence, exactly like a web page (F4).
    """

    store: KnowledgeStore
    scope: Callable[[], AccessScope]
    name: str = "knowledge_base"

    async def search(self, query: str, limit: int) -> list[RawHit]:
        scope = self.scope()
        hits = await self.store.search(query, scope, k=limit)
        # Audit line: who searched, within which scope, and which chunks came back. The query
        # text stays out of the log (it may hold personal data); the trace has it if enabled.
        log.info(
            "kb.search",
            tenant_id=scope.tenant_id,
            clearance=scope.clearance,
            roles=list(scope.roles),
            chunk_ids=[h.chunk_id for h in hits],
        )
        return [
            RawHit(
                title=f"{h.title} ({h.access_level})",
                url=f"kb://{h.chunk_id}",
                snippet=h.text,
            )
            for h in hits
        ]
