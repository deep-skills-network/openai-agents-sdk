"""Knowledge base search that only returns what the caller may read (plan step 4a, ADR-0011).

Every chunk carries metadata: `tenant_id`, `access_level` (public < internal < confidential,
from policy/rbac.yaml), `allowed_roles` (empty means any role) and `owner_id`. A search takes an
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
from collections.abc import Callable
from dataclasses import dataclass, field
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


@dataclass(frozen=True)
class AccessScope:
    """What a caller may read. Built only from a verified Principal (`scope_for`)."""

    tenant_id: str
    clearance: int  # highest access level index the caller may read
    roles: tuple[str, ...]  # the caller's role and every role it inherits
    can_ingest: bool = False

    def allows(self, chunk: Chunk) -> bool:
        return (
            chunk.tenant_id == self.tenant_id
            and chunk.level <= self.clearance
            and (not chunk.allowed_roles or any(r in self.roles for r in chunk.allowed_roles))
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


def scope_for(principal: Principal, policy: Policy) -> AccessScope:
    """The only way to build a scope for a request: identity from the token, rules from YAML."""
    return AccessScope(
        tenant_id=principal.org_id or DEFAULT_TENANT,
        clearance=policy.spec.access_levels.index(principal.access_level),
        roles=policy.lineage(principal.role),
        can_ingest=principal.can("kb:ingest"),
    )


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


def _check_ingest(doc: Document, scope: AccessScope, policy: Policy) -> None:
    if not scope.can_ingest:
        raise KnowledgeError("this caller may not add documents (kb:ingest)")
    if doc.access_level not in policy.spec.access_levels:
        raise KnowledgeError(f"unknown access level {doc.access_level!r}")
    if doc.tenant_id != scope.tenant_id:
        raise KnowledgeError("documents can only be added to your own tenant")
    if policy.spec.access_levels.index(doc.access_level) > scope.clearance:
        raise KnowledgeError("you cannot add a document above your own access level")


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
            ),
        )

    def _verify(self) -> None:
        try:
            db.check_app_role(self.dsn, "kb_chunks", "infra/db/001_knowledge.sql")
        except db.DatabaseRoleError as exc:
            raise KnowledgeError(str(exc)) from None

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
        return await asyncio.to_thread(self._search, query, scope, k)

    def _ingest(self, doc: Document, scope: AccessScope) -> int:
        chunks = chunk_document(doc, self.policy)
        with self._connect() as conn, conn.cursor() as cur:
            self._set_scope(cur, scope)
            cur.execute("DELETE FROM kb_chunks WHERE doc_id = %s", (doc.doc_id,))
            for c in chunks:
                cur.execute(
                    "INSERT INTO kb_chunks (chunk_id, doc_id, tenant_id, access_level,"
                    " allowed_roles, owner_id, source, title, body, embedding)"
                    " VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s::vector)",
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
                    ),
                )
        return len(chunks)

    async def ingest(self, doc: Document, scope: AccessScope) -> int:
        _check_ingest(doc, scope, self.policy)
        return await asyncio.to_thread(self._ingest, doc, scope)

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
