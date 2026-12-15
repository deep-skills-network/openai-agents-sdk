# Sign-in and roles

The API knows who is calling and lets each role do only what `policy/rbac.yaml` allows.
Design: [ADR-0006](adr/0006-clerk-identity.md) (identity with Clerk) and
[ADR-0007](adr/0007-rbac-policy.md) (roles in a reviewed policy file). Threats: T9 and T10 in
the [threat model](threat-model.md).

This page covers the backend. The Next.js sign-in screen with Clerk is on the
[sign-in screen](sign-in-ui.md) page. Without a Clerk app you can sign tokens yourself with
`scripts/dev_auth.py`, which the API checks exactly as it checks Clerk's.

## How a request is checked

```
Authorization: Bearer <session token>
        │
        ▼
auth.py      verify the token (RS256, exp/nbf/sub, azp, issuer)      ── 401 if not
        │    role claim → policy.principal()                         ── 403 if missing or unknown
        ▼
api.py       require("<permission>") on the route                    ── 403 if the role lacks it
        │    POST /api/research also needs model:live when not offline
        ▼
context.py   run_agent: each agent gets only the tools the role allows
base.py      plan(): searches are planned only on allowed sources
        ▼
tools        run_search, read_page, deliver_report check again        ── PERMISSION_DENIED
```

Each layer is tested on its own, because each must hold even when another is wrong.

| Mode | When | Who you are |
|---|---|---|
| `clerk` | `RA_CLERK_JWT_KEY` is set | the token's `sub` and `role` claim |
| `shared-token` | only `RA_ACCESS_TOKEN` is set | `demo-user` with `RA_DEV_ROLE` (default `analyst`) |
| `none` | neither | `anonymous` with `RA_DEV_ROLE` |

`RA_ENVIRONMENT=production` refuses to start without `RA_CLERK_JWT_KEY` or with
`RA_ACCESS_TOKEN` still set. `GET /api/health` shows the mode as `auth_mode`. The CLI,
notebooks and evals don't go through the API; they run as the local operator with the `admin`
role, so local work is unchanged.

## Roles

| Role | Access level | Adds | In practice |
|---|---|---|---|
| `viewer` | public | `kb:search`, `chats:read:own` | can sign in and read their own runs, cannot start one |
| `learner` | public | `research:run`, `chats:write:own`, `kb:upload` | offline runs only; GitHub and papers, no general web; private uploads |
| `analyst` | internal | `model:live`, `source:web`, `read_page` | live model, every source |
| `approver` | internal | `report:approve` | can deliver a report after human approval |
| `admin` | confidential | `kb:ingest`, `kb:moderate`, `runs:read:all`, `audit:read`, `evals:run` | adds knowledge base documents; reads confidential ones; lists and deletes uploads but cannot search them |

Each role includes everything above it. The file also maps every tool and every protected
route to a permission. Anything not listed is refused.

## Try it

### 1. Tests (no keys, no network)

```bash
uv run pytest tests/test_auth_rbac.py -q
```

Expected: every test passes, none skipped. The role-by-route matrix grows by five tests for
each route added to `rbac.yaml`. The tests make their own key pair and sign tokens with it.

### 2. The API with local tokens

```powershell
uv run python scripts/dev_auth.py keys
```

It prints two lines. Add them to `.env`:

```
RA_CLERK_JWT_KEY="-----BEGIN PUBLIC KEY-----\nMIIB...\n-----END PUBLIC KEY-----"
RA_CLERK_AUTHORIZED_PARTIES=["http://localhost:3000"]
```

Start the API in one terminal and try each role from another (PowerShell shown; in bash use
`t=$(uv run python scripts/dev_auth.py token learner)` and `curl`):

```powershell
uv run research-assistant serve

$t = uv run python scripts/dev_auth.py token learner
curl.exe -s http://127.0.0.1:8000/api/me -H "Authorization: Bearer $t"
```

| Try | Expected |
|---|---|
| `/api/me` with no header | `401` `Sign in first: send Authorization: Bearer <session token>.` |
| `/api/me` as `learner` | `"role":"learner","access_level":"public"` and four permissions |
| `/api/me` as `superuser` | `403` `Role 'superuser' is not in the access policy.` |
| `POST /api/research` as `viewer` | `403` `Your role (viewer) does not have research:run.` |
| `POST /api/research` as `learner` | runs; the last event's `access_denials` is `["learner: search_web (not planned)"]` and no evidence id starts with `W` |
| `POST /api/research` as `analyst` | runs with web evidence (`W1`, `W2`, ...) and no denials |
| a token made with `--minutes -1` | `401` `Session token has expired; sign in again.` |
| a token made with `--azp https://evil.example` | `401` `Session token was issued for another app (azp).` |

The easiest way to run research as a role is the browser UI: open http://127.0.0.1:8000,
paste the token into **Access token** and run a question. From the command line:

```powershell
'{"query": "Compare agent frameworks for production", "workflow": "chain"}' |
  Out-File -Encoding ascii body.json
curl.exe -s -N http://127.0.0.1:8000/api/research -H "Authorization: Bearer $t" `
  -H "Content-Type: application/json" --data "@body.json"
```

Remove the two lines from `.env` to go back to the open local mode.

### 3. See it fail

| Break this | Test that catches it |
|---|---|
| Delete the two `may_use_tool` lines at the top of `run_search` in `tools/function_tools.py` | `test_tool_call_refuses_without_permission`. The learner run still passes, because `plan()` never asked for the web: that is defence in depth |
| Add `source:web` to `learner` in `policy/rbac.yaml` | `test_agent_build_removes_tools` and `test_learner_run_uses_only_allowed_sources` |
| Change `POST /api/research: research:run` to `null` in `policy/rbac.yaml` | `test_role_by_route_matrix[viewer-POST /api/research]` |
| Add `"verify_signature": False` to the options in `auth.py` | the `signed by another key` and `role edited after signing` cases |
| Add a new tool to an agent without a line under `tools:` | `test_every_agent_tool_is_in_the_policy` |

Undo with `git checkout -- src policy`.

## What is not covered yet

- A deleted or banned user keeps access until their session token expires (Clerk's default is
  60 seconds), because verification makes no call to Clerk. Revoke the session in the Clerk
  dashboard to end it sooner.
- `kb:search`, `kb:ingest`, `kb:upload` and `kb:moderate` guard the knowledge base routes, and `kb:search` the agents'
  `search_knowledge_base` tool ([knowledge base](knowledge-base.md)).
  `runs:read:all` and `audit:read` are in the policy but no route uses them yet.
- Red-team case A1 (a learner asking for admin-only actions) joins the red-team gate with the
  rest of step 5.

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
