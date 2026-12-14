# Saved chats per user

Each signed-in user can keep their research as chats: ask a question inside a chat, come back
later, rename it, delete it, or export everything. A user only ever sees their own chats. The
owner comes from the verified sign-in token, never from the request body, and on Postgres the
database itself hides every other user's rows. Design: [ADR-0011](adr/0011-data-layer-pgvector.md).
Roles: [sign-in and roles](auth-rbac.md). Threat: T7 in the [threat model](threat-model.md).

This is plan step 4b. It follows the [knowledge base](knowledge-base.md) (step 4a) and uses the
same pattern: one rule, two stores, row-level security on Postgres.

## How it works

```
POST /api/chats/{chat_id}/messages {"query": "...", "workflow": "chain"}  +  Bearer <token>
  │ auth.py: verified token → Principal(user, role, org)
  │ chats.owner_for(): Owner(tenant = Clerk organization id or "default", user = token subject)
  │ rbac.yaml: research:run (route) and chats:write:own (checked in the route)
  ▼
store.get(owner, chat_id)            another user's chat → None → 404 "Chat not found."
service.run(question)                the same checks as POST /api/research (model:live, rate limit)
store.add_messages(owner, chat_id, [question, report])
  memory   : a dict; the owner is compared in Python
  postgres : one transaction: set_config('app.tenant_id', …, true), set_config('app.user_id', …, true),
             then UPDATE/INSERT … → the policies in 002_chats.sql refuse rows that are not yours
```

| Route | Permission | What it does |
|---|---|---|
| `GET /api/chats` | `chats:read:own` | Your chats, most recently used first (no messages) |
| `POST /api/chats` | `chats:write:own` | New chat; `{"title": "..."}` is optional |
| `GET /api/chats/{chat_id}` | `chats:read:own` | One chat with its messages |
| `PATCH /api/chats/{chat_id}` | `chats:write:own` | Rename: `{"title": "..."}` |
| `DELETE /api/chats/{chat_id}` | `chats:write:own` | Delete (`204`); gone for you at once |
| `POST /api/chats/{chat_id}/messages` | `research:run` + `chats:write:own` | Ask a question; saves the question and the report |
| `GET /api/chats/export` | `chats:read:own` | Every chat of yours with its messages, as JSON |

Viewers can read and export (they start with no chats); learners and above can write.

Choices worth teaching:

- **404, not 403, for someone else's chat.** A `403` says "this chat exists, you just can't see
  it". Another user's chat, a deleted chat, a random UUID and a string that is not a UUID all
  get the same `404 "Chat not found."`. Ids are random UUIDs, so they cannot be guessed in order.
- **The owner comes from the token.** `owner_for(principal)` is the only way an owner is made.
  Sending `user_id` or `chat_id` in a body is a `422` (`extra="forbid"`).
- **The database checks the owner too.** On Postgres every table has row-level security with
  `FORCE`, keyed on `app.tenant_id` and `app.user_id`. A query that forgets the owner filter
  gets the caller's rows only, and an insert that claims to be someone else is refused
  (`test_rls_hides_other_owners_rows_from_raw_sql`, `test_rls_refuses_writing_into_someone_elses_chat`).
  Messages carry the owner too, with a foreign key to the chat *and* its owner, so a message can
  never be attached to a chat of another user.
- **Row-level security does not fix a wrong owner.** If the API built the owner from the request
  body, the database would happily scope the query to that (wrong) owner. RLS catches a missing
  filter, not a wrong source. Same lesson as BF-11 for the knowledge base.
- **Soft delete, then purge.** Delete sets `deleted_at`; the chat disappears for its owner at
  once. `research-assistant chats purge` removes deleted chats older than
  `RA_CHAT_RETENTION_DAYS` (default 90) for good, with their messages. On Postgres the purge is
  itself a policy: `DELETE` is only allowed for rows deleted longer ago than the retention period.
- **Only the question and the report are kept.** Not tool output, not fetched pages. And saved
  messages are **not sent back to the model** yet: each question is researched on its own. Chat
  history is memory, and memory is an injection channel (a poisoned report would be replayed into
  every later prompt). Replaying history safely is a later step with its own red-team case.
- **Same checks as a plain run.** Asking inside a chat goes through `model:live`, the rate limit
  and the workflow check, shared with `POST /api/research` (`_check_research` in `api.py`).

## Try it without a database

With no `RA_DATABASE_URL` the API keeps chats in memory: they work, and vanish on restart.

```bash
uv run pytest tests/test_chats.py -v
uv run research-assistant serve
```

Then, with local tokens from `scripts/dev_auth.py` ([sign-in and roles](auth-rbac.md)), say
`$L` for a learner and `$A` for an analyst:

| Call | Expected |
|---|---|
| `POST /api/chats {}` as learner | `201`, `"title": "New chat"`, an `id` |
| `POST /api/chats/<id>/messages {"query": "Compare agent frameworks for production"}` as learner | `201`, two messages: `user` and `assistant` with a `run_id` |
| `GET /api/chats/<id>` as learner | the chat, now titled from the first question |
| `GET /api/chats/<id>` as analyst | `404 "Chat not found."` (and the same for `PATCH`, `DELETE`, `POST …/messages`) |
| `GET /api/chats` as analyst | the learner's chat is not listed |
| `POST /api/chats {"user_id": "user_analyst"}` as learner | `422`: the body cannot set the owner |
| `POST /api/chats {}` as viewer | `403 ... does not have chats:write:own` |
| `DELETE /api/chats/<id>` as learner, then `GET` | `204`, then `404` |
| `GET /api/chats/export` as learner | only the learner's chats, with messages |

## Run it on Postgres

Use the same database and the same `ra_app` role as the [knowledge base](knowledge-base.md#run-it-on-postgres).

1. **Apply the schema** as the owner (Neon: `neondb_owner`; local: `postgres`): run
   `infra/db/002_chats.sql` after `001_knowledge.sql`. It creates `chat_conversations`,
   `chat_messages`, their policies and grants. It is safe to run again.
2. **Keep `RA_DATABASE_URL` on `ra_app`**, as for the knowledge base. Start-up refuses the owner,
   a superuser or a `BYPASSRLS` role ("row-level security would not apply").
3. **Check:** `GET /api/chats` answers `"backend": "postgres"`. Restart the API and your chats
   are still there.
4. **Purge on a schedule** (optional): `uv run research-assistant chats purge` (or
   `--days 30`). Run it daily from a scheduled job once deployed (step 6).

CI applies both files twice to a throwaway `pgvector/pgvector` container and runs
`tests/test_chats.py` against it, including the raw-SQL and purge checks. It never connects to Neon.

## See it fail

| Change | What breaks |
|---|---|
| In `MemoryChatStore._mine`, drop `row.owner != owner` | `test_a_chat_is_visible_to_its_owner_only`, `test_api_another_users_chat_is_404_not_403` |
| In `PostgresChatStore._get`, drop the owner from the `WHERE` | nothing: row-level security still hides the row. Then also run `ALTER TABLE chat_conversations DISABLE ROW LEVEL SECURITY` and watch the Postgres tests fail |
| Return `403` instead of `404` for someone else's chat | `test_api_another_users_chat_is_404_not_403` |
| Build the owner from a `user_id` in the body | `test_api_owner_comes_from_the_token_not_the_body`; RLS does not help (why?) |
| Drop `deleted_at IS NULL` from `_get` | `test_delete_hides_the_chat_at_once` |
| Remove `AND deleted_at < now() - …` from the `chat_conv_purge` policy | `test_purge_removes_only_old_deleted_chats` |

## Not covered yet

- A chat list in the web UI (`web/`). The API is ready; the screen comes with the UI work.
- Sending earlier messages to the model, with a red-team case for poisoned history.
- Per-user quotas on the number of chats and messages, and an audit row for each export.
- With sign-in off, everyone shares one owner (`anonymous`, or `demo-user` with the shared
  access token): use Clerk sign-in whenever chats matter (residual risk in T7).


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
