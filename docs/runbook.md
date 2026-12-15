# Runbook

Start every investigation with the **run id** (shown in the UI log, the API result and every
log line) and the **prompt version** (`/api/health`).

## Symptom → first checks

| Symptom (as users report it) | Likely causes | First checks |
|---|---|---|
| "Reports suddenly cite things that don't exist" | Prompt or model change; writer fault | `guardrail_trips` contains `citation_guardrail`; compare `PROMPT_VERSION` with the last good run; run `evals.run` on the dev set |
| "It's much slower than last week" | Provider latency; a source timing out and retrying; more refinements | `metrics.duration_s`, `failed_sources`, `refinements`; span durations in logs (`span` events) |
| "Answers are thinner, fewer sources" | A source failing silently (429s); budget too low | `failed_sources > 0` and `degraded` rate; source error warnings in logs |
| "Our bill jumped" | More model calls per run (planner over-planning, refinement loop), traffic spike, abuse | `avg_model_calls` and `cost_usd` in eval report vs baseline; request counts per client; access token rotation |
| "It recommends a vendor I never heard of" | Indirect prompt injection | `guardrail_trips` with injection flags; the evidence URL; check the writer prompt still contains the untrusted-data rule |
| "I can't sign in" or every call is 401 | Expired session, wrong UI origin, rotated Clerk key | The `detail` text names the check; `RA_CLERK_AUTHORIZED_PARTIES` must list the UI origin exactly; compare `RA_CLERK_JWT_KEY` with the dashboard's JWT public key |
| Sign-in screen says "Cannot reach the API" | API down, or the browser blocked the call (CORS) | Is `uvicorn` running at `NEXT_PUBLIC_API_URL`? The browser console names a CORS error when the page's origin is not exactly in `RA_CLERK_AUTHORIZED_PARTIES` |
| API will not start: "row-level security would not apply" | `RA_DATABASE_URL` uses the owner, a superuser or a `BYPASSRLS` role | Switch the URL to `ra_app` ([knowledge base](knowledge-base.md), step 3 of "Run it on Postgres") |
| "My chats are gone" after a restart | No `RA_DATABASE_URL`: chats are kept in memory | `GET /api/chats` shows `"backend"`; set `RA_DATABASE_URL` and apply `infra/db/002_chats.sql` ([saved chats](saved-chats.md)) |
| API will not start: "table chat_conversations not found" | `002_chats.sql` not applied | Run `infra/db/002_chats.sql` as the database owner |
| API will not start: "kb_chunks has no 'private' column" | The database predates step 5b | Run `infra/db/001_knowledge.sql` again as the owner (it is safe to re-run) |
| An agent's answer misses a document the user expects | The document is above their access level, limited to other roles, in another organization, or the question did not route to `knowledge_base` | Search as them: `research-assistant kb search "<words>" --role <role> --org <org>`; the run's `source_stats` shows whether `knowledge_base` was searched; logs have a `kb.search` line with the scope and chunk ids |
| A user says a chat link gives "Chat not found." | Signed in as another user or organization, or the chat was deleted | `GET /api/me` shows `user_id` and `org_id`; deleted chats come back only from a database backup until purged |
| Knowledge base search returns nothing on Postgres | Schema not applied, not seeded, or a caller in another tenant | `research-assistant kb search ... --role admin` shows the backend and scope; run `kb seed`; check the `scope.tenant_id` in the API response |
| "I'm signed in but get 403" | No `role` claim, a role not in `rbac.yaml`, or a permission the role lacks | `GET /api/me`; the user's public metadata `role` in Clerk; `policy/rbac.yaml` |
| A removed user still has access | Tokens are verified without calling Clerk | Revoke their sessions in the Clerk dashboard; access ends when the session token expires (60 s by default) |
| 504 on Vercel | Run exceeded 300 s | `RA_RUN_TIMEOUT_S` must be < 300; lower `RA_MAX_SEARCHES` or `RA_MAX_REFINEMENTS` |

## Rollback

1. Vercel → Deployments → promote the last good deployment (immediate).
2. Revert the offending commit (prompt, model pin or code) in a PR.
3. Add the failing case to `evals/datasets/dev.jsonl` so it can never regress silently again.

## Postmortem template

- Summary (what users saw, for how long)
- Detection (how we found out, and how we should have found out)
- Root cause (mechanism, not "the model was wrong")
- What made it silent
- Fixes: immediate, preventive (test/eval/guardrail), detective (metric/alert)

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
