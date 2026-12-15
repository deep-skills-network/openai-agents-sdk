# ADR-0011: Postgres with pgvector, row-level security and saved chats

- Status: proposed
- Date: 2026-12-13
- Approver: (pending design review)

## Context

We need per-user chat history, a knowledge base that different roles see differently, and
retrieval that cannot leak a document to someone who may not read it. Run state today is
in-memory or file based.

## Decision

- **Store:** Postgres with the pgvector extension, hosted on Neon's free plan (scale to zero).
  Qdrant with payload filters stays a documented alternative.
- **Documents:** each chunk carries `tenant_id`, `access_level` (0 public, 1 internal,
  2 confidential), `allowed_roles`, `owner_id`, `source` and `ingested_at`.
- **Isolation:** row-level security on every table. Each request runs in a transaction that sets
  `app.tenant_id`, `app.user_id`, `app.clearance` and `app.roles` with `SET LOCAL`; policies compare
  rows against those values. The application role is not the table owner, so policies always apply.
- **Retrieval:** filters are applied in the same SQL as the vector search (pre-filtering), with
  pgvector iterative index scans so filtered queries still return enough results.
- **Chats:** our own `chat_conversations` and `chat_messages` tables, keyed by tenant, user and
  conversation id, with soft delete. (Changed in step 4b: the Agents SDK `SQLAlchemySession` was
  the first plan; see the step 4b notes below.)

## Implementation notes (step 4a, knowledge base)

- `src/research_assistant/knowledge.py`, schema `infra/db/001_knowledge.sql`, guide
  `docs/knowledge-base.md`.
- **Scope:** `tenant_id` is the Clerk organization id, or `default` for users with no
  organization. `app.roles` holds the caller's role and every role it inherits
  (`Policy.lineage`), so a document limited to approvers is readable by admins.
- **Policies:** one SQL function `kb_can_read` for `SELECT` and `DELETE`; `INSERT` also needs
  `app.can_ingest = 'on'` (from `kb:ingest`), the caller's tenant and a level at or below the
  caller's clearance. The primary key is `(tenant_id, chunk_id)`, so two tenants can use the same
  document id without one learning about the other through a key clash.
- **App role:** `ra_app` owns nothing and has no `BYPASSRLS`; `FORCE ROW LEVEL SECURITY` is on as
  well. The store checks its own role at start-up and refuses a superuser, a `BYPASSRLS` role or
  the owner.
- **Driver:** psycopg 3, synchronous, in a worker thread. The async driver needs a selector event
  loop, which uvicorn does not use on Windows, and several learners run Windows.
- **Embeddings:** a free hashing embedder (256 dimensions) so tests are exact and offline. A
  real embedding model changes only `embed()` and the column width.
- **No database needed to learn it:** without `RA_DATABASE_URL`, an in-memory store applies the
  same rule in Python, seeded from `fixtures/kb/`. Both stores run the same tests.

## Implementation notes (step 4b, saved chats)

- `src/research_assistant/chats.py`, shared helpers `src/research_assistant/db.py`, schema
  `infra/db/002_chats.sql`, guide `docs/saved-chats.md`.
- **Why not `SQLAlchemySession`:** it needs an async driver (`asyncpg`), which we avoid for
  Windows (see the driver note above), and its tables would sit outside our row-level security
  policies. Our two tables use the same `set_config(..., true)` pattern as the knowledge base.
- **Owner:** `(tenant_id, user_id)` from the verified principal. Policies compare both columns
  with `app.tenant_id` and `app.user_id`. Messages carry the owner too, with a composite foreign
  key to `(id, tenant_id, user_id)` of the chat, so a message cannot point at another user's chat.
- **Not found, not forbidden:** another user's chat, a deleted chat and an id that is not a UUID
  all return `404`.
- **Delete:** soft (`deleted_at`). `research-assistant chats purge` deletes chats deleted longer
  ago than `RA_CHAT_RETENTION_DAYS` (default 90). The `DELETE` policy allows only that, and only
  when the purge sets `app.purge = 'on'`; the purge has no `WHERE`, the policy is the filter.
- **What is stored:** the question and the final report. Saved messages are not replayed to the
  model yet, because history is an injection channel; that comes with its own red-team case.

## Consequences

- One database for documents, vectors, chats and audit rows keeps the demo simple.
- Neon cold starts add latency to the first query after idle.
- Free-plan limits (storage and compute hours) cap the size of the demo knowledge base.

## Implementation notes (step 5, the agents' tool)

- `search_knowledge_base(query)` in `tools/function_tools.py`; provider `KnowledgeSearch` in
  `knowledge.py`; source `SourceKind.KB` (`"knowledge_base"`, evidence ids `K1`, `K2`, ...).
- **Scope:** `ResearchService._new_context` binds the provider to
  `scope_for(ctx.principal, policy)`, read at each search, so the principal the API sets from
  the token is the one that counts. The model passes only the query.
- **One store:** the API builds its knowledge base once and hands it to the research service, so
  the agents and `POST /api/kb/search` read the same data under the same rules.
- **Untrusted text:** chunks pass through `EvidenceStore.add` (cleaning, injection flags,
  neutraliser) and reach the model inside `<untrusted_data>`, like web results.
- **Policy:** `search_knowledge_base` and `research_knowledge_base` need `kb:search` (every role).
  The router prompt (version `2026.12.1`) knows the new source.
- **Private uploads (step 5b):** a `private` column and an owner filter (`app.user_id`). Only
  the owner searches an upload. `kb:moderate` (admin) lists and deletes uploads in the tenant
  but never searches them: removing abuse does not need reading private notes, so we chose
  this over the plan's first idea of "uploader and admins". Re-run `001_knowledge.sql` on an
  existing database to add the column and policies.

## Security impact

Adds T11 (cross-tenant or cross-level retrieval leakage). Narrows T7: saved chats are isolated
per user by the API and by row-level security.

## Cost impact

Free on Neon's free plan at course scale. A paid plan is needed only for always-on compute or more storage.

## Verification

`tests/test_kb_tool.py` and red-team cases F1 to F4 check the agents' tool: one argument only,
each role and tenant finds only its documents through the agents, the scope follows the
principal and not the prompt, and an injected chunk is flagged and neutralised.

`tests/test_kb_uploads.py` and red-team case F5 check private uploads: only the owner finds
one, moderation lists and deletes but never searches, ids are reserved, deleting removes the
text, and in Postgres the policies refuse an upload for another user.

`tests/test_knowledge.py` runs the same expectations against the in-memory store everywhere and
against Postgres in CI's `postgres` job (a `pgvector/pgvector` container): every role and tenant
finds exactly its documents, filtering happens before ranking, a missing scope returns nothing
rather than everything, the body cannot set the scope, and a role that would bypass row-level
security is refused. `tests/test_chats.py` does the same for saved chats: another user or tenant
gets nothing (and `404` over HTTP), raw SQL without the owner set sees no rows, an insert into
another user's chat is refused, and purge removes only chats deleted before the retention period.

---

<!-- skillup-branding:start -->
## About the mentor

**Sanjay Negi** brings 23+ years of industry experience and helps experienced software engineers and technology leaders transition into high-value AI roles, including **AI Engineer**, **Forward Deployed Engineer**, and **GenAI Architect**. He has trained more than 1,100 experienced engineers.

<p align="center">
  <img src="../assets/SkillUpWithSanjay.png" alt="#SkillUpWithSanjay logo" width="60">
</p>

<p align="center">
  <strong>#SkillUpWithSanjay</strong><br>
  <a href="https://www.sanjaynegi.in" target="_blank" rel="noopener noreferrer">Website</a>
  &nbsp;&middot;&nbsp;
  <a href="https://www.linkedin.com/in/sanjay-negi-ai/" target="_blank" rel="noopener noreferrer">LinkedIn</a>
</p>
<!-- skillup-branding:end -->
