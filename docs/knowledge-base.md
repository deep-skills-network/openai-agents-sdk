# Knowledge base filtered by access

Search over company documents that only ever returns what the caller may read. The filter
comes from the verified sign-in token and `policy/rbac.yaml`, never from the request body or the
model, and it runs before ranking. Design: [ADR-0011](adr/0011-data-layer-pgvector.md). Roles:
[sign-in and roles](auth-rbac.md). Threat: T11 in the [threat model](threat-model.md).

This is plan step 4a. [Saved chats per user](saved-chats.md) (step 4b) use the same pattern; a
knowledge base tool for the agents comes next.

## How it works

```
POST /api/kb/search {"query": "...", "k": 5}  +  Authorization: Bearer <token>
  │ auth.py: verified token → Principal(user, role, org)
  │ knowledge.scope_for(): tenant  = the Clerk organization id, or "default"
  │                        clearance = the role's access level (public 0, internal 1, confidential 2)
  │                        roles   = the role and every role it inherits (admin → approver → …)
  ▼
store.search(query, scope, k)
  memory   : keep chunks the scope allows, then rank by cosine similarity
  postgres : one transaction: set_config('app.tenant_id', …, true) and friends, then
             SELECT … ORDER BY embedding <=> query LIMIT k
             → the row-level security policy drops every row the scope may not read
```

Every chunk carries `tenant_id`, `access_level`, `allowed_roles` (empty means any role at or
above the level) and `owner_id`. A chunk is readable when all three hold:

1. its tenant is the caller's tenant
2. its level is at or below the caller's clearance
3. it has no role list, or the list names the caller's role or a role the caller inherits

The response echoes `scope`, so you can see exactly what the store was told about you.

Choices worth teaching:

- **Filter before ranking.** Rank first and filter after, and a forbidden document can take the
  only top-k place, so the caller gets fewer (or no) results and learns that *something* ranked
  higher. `test_filter_before_ranking` shows it with `k=1`.
- **The database enforces it, not the query.** The Postgres search has no `WHERE` clause on
  purpose: row-level security is the filter, so a query that forgets one still leaks nothing.
  With no scope set, the policy returns no rows, not all rows (tested).
- **`SET LOCAL`, not `SET`.** `set_config(name, value, true)` ends with the transaction, so a
  pooled connection cannot carry one user's scope into the next user's query.
- **Connect as a role the policy applies to.** Superusers and roles with `BYPASSRLS` skip
  row-level security, and a table owner skips it unless `FORCE ROW LEVEL SECURITY` is on. The app
  connects as `ra_app` and refuses to start if its role is a superuser, has `BYPASSRLS` or owns
  the table.
- **The body cannot widen the scope.** Sending `tenant_id` or `access_level` in a request is a
  `422`, and a new document's tenant and owner come from the token.
- **Free, offline embeddings.** `embed()` hashes words into 256 numbers. It matches shared words,
  not meaning, which keeps tests exact and costs nothing. A real embedding model only changes
  `embed()` and the column width.

## Try it without a database

The API seeds an in-memory knowledge base from `src/research_assistant/fixtures/kb/` at start-up
(eight made-up documents; the table in that folder's README says who can read each one).

```bash
uv run research-assistant kb search "release approval checklist" --role analyst   # nothing
uv run research-assistant kb search "release approval checklist" --role approver  # found
uv run research-assistant kb search "acme onboarding notes" --role viewer --org org_acme
uv run pytest tests/test_knowledge.py -v
```

Over HTTP, with local tokens from `scripts/dev_auth.py` ([sign-in and roles](auth-rbac.md)):

| Call | Expected |
|---|---|
| `POST /api/kb/search {"query": "model api pricing contract"}` as `learner` | `scope.clearance` is `public`; no confidential documents in `hits` |
| the same as `admin` | `vendor-pricing-contract` first |
| the same as `learner` with `"access_level": "confidential"` in the body | `422`: the body cannot set the scope |
| `POST /api/kb/documents` as `approver` | `403 ... does not have kb:ingest` |
| `POST /api/kb/documents {"doc_id": "on-call", "title": "On-call runbook", "body": "Restart the API.", "access_level": "internal"}` as `admin` | `201`, `tenant_id` from the token |

## Run it on Postgres

Free options: Neon's free plan in the cloud, or the `pgvector/pgvector` Docker image locally.
Needs pgvector 0.8 or later (for iterative index scans).

1. **Create the database.** On Neon: create a project (free plan), open the SQL Editor on the
   default database. Locally:
   `docker run -d --name ra-db -e POSTGRES_PASSWORD=pick-one -p 5432:5432 pgvector/pgvector:0.8.7-pg17`.
2. **Apply the schema** as the owner (Neon: `neondb_owner`; local: `postgres`): paste or run
   `infra/db/001_knowledge.sql`. It creates the `vector` extension, the `kb_chunks` table, the
   policies and a `ra_app` role that cannot log in yet. It is safe to run again.
3. **Let the app role log in**, with a password you generate:
   `ALTER ROLE ra_app WITH LOGIN PASSWORD '<a long random password>';`
   Create `ra_app` this way (with SQL), not in Neon's Roles page, so it gets no extra rights.
4. **Point the app at it** in `.env`, using `ra_app`, never the owner:
   `RA_DATABASE_URL=postgresql://ra_app:<password>@<host>/<database>?sslmode=require`
   (Neon shows the host on the project's Connect page; locally use `localhost:5432/postgres`
   without `sslmode`).
5. **Seed and check:** `uv run research-assistant kb seed`, then the searches above. The first
   line of `kb search` says `postgres store`.

If start-up stops with "row-level security would not apply", the URL uses the owner or another
role that bypasses the policies: switch it to `ra_app`.

CI runs the same tests against a throwaway `pgvector/pgvector` container in the `postgres` job,
plus the two database-only checks. It never connects to Neon.

## See it fail

| Change | What breaks |
|---|---|
| In `MemoryKnowledgeStore.search`, rank all chunks and filter the top k afterwards | `test_filter_before_ranking` |
| Drop `AND row_level <= …` from `kb_can_read` in the SQL | the Postgres run of `test_each_role_finds_exactly_its_documents` |
| Connect as the owner (`RA_DATABASE_URL` with `postgres`) | start-up refuses; `test_store_refuses_a_role_that_bypasses_rls` |
| Change `set_config(..., true)` to `false` | the scope outlives the transaction on a pooled connection (discuss: why does no test catch it with one connection per query?) |
| Take `extra="forbid"` off `KbSearchRequest` | `test_api_search_uses_the_token_not_the_body` |

## Not covered yet

- An agent tool that searches the knowledge base, with indirect prompt injection cases for
  retrieved text (step 5 red-team cases F1 to F5).
- A connection pool (step 8). Each query opens a connection; Neon's pooled host keeps that cheap.
- Deleting documents through the API, and an audit row for each search (`audit:read`).


---

<!-- skillup-branding:start -->
## About the mentor

**Sanjay Negi** brings 23+ years of industry experience and helps experienced software engineers and technology leaders transition into high-value AI roles, including **AI Engineer**, **Forward Deployed Engineer**, and **GenAI Architect**. He has trained more than 1,100 experienced engineers.

<p align="center">
  <img src="assets/SkillUpWithSanjay.png" alt="#SkillUpWithSanjay logo" width="60">
</p>

<p align="center">
  <strong>#SkillUpWithSanjay</strong><br>
  <a href="https://www.sanjaynegi.in" target="_blank" rel="noopener noreferrer">Website</a>
  &nbsp;&middot;&nbsp;
  <a href="https://www.linkedin.com/in/sanjay-negi-ai/" target="_blank" rel="noopener noreferrer">LinkedIn</a>
</p>
<!-- skillup-branding:end -->
