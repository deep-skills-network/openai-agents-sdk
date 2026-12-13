# ADR-0007: Role-based access control in a reviewed policy file

- Status: proposed
- Date: 2026-12-13
- Approver: (pending design review)

## Context

Different signed-in users need different tools, models, data and actions. Clerk's free plan
has no custom roles, and keeping permissions in a vendor dashboard hides them from code review.

## Decision

Roles map to permissions and an access level in `policy/rbac.yaml`, owned through CODEOWNERS:

| Role | Access level | Adds these permissions |
|---|---|---|
| `viewer` | public | `kb:search`, `chats:read:own` |
| `learner` | public | `research:run` (offline runs only, see below), `chats:write:own` |
| `analyst` | internal | `model:live`, `source:web`, `read_page` |
| `approver` | internal | `report:approve` |
| `admin` | confidential | `kb:ingest`, `runs:read:all`, `audit:read`, `evals:run` |

Each role includes the permissions of the roles above it. The file also lists every
permission (so a typo fails at load), every model-callable tool with the permission it needs,
and every protected route. `src/research_assistant/policy.py` loads and checks it at start-up:
an unknown permission, an unknown parent role, an inheritance loop or a role whose access
level is below its parent's stops the app.

Enforcement happens three times:

1. **API:** a `require("<permission>")` FastAPI dependency per route. `POST /api/research`
   also needs `model:live` unless the deployment is offline (scripted model, fixture search).
   For now that keeps `learner` on offline runs; a cheaper live model for learners is a later
   change.
2. **Agent build:** `ResearchContext.run_agent` hands each agent only the tools the role
   allows, and `plan()` only plans searches on sources the role may use. An agent left with
   no tools is not run.
3. **Tool call:** `run_search`, `read_page` and `deliver_report` check the principal in the
   run context again and return `PERMISSION_DENIED` instead of acting.

Deny by default: an unknown role, tool or permission is refused. The model never sees or sets
roles; "act as admin" in a prompt changes nothing. Refusals are recorded in
`RunMetrics.access_denials`. They do not degrade the run status, because they are the policy
working. The CLI, notebooks and evals run as the local operator with the `admin` role; the
API never uses that principal.

## Consequences

- Permissions are diffable and reviewable like code.
- A test generated from `rbac.yaml` checks every role against every route and tool, so the
  file and the code cannot drift.
- Changing a user's role in Clerk takes effect on the next token refresh (about a minute).

## Security impact

Adds threat-model row T10 (privilege escalation through the prompt or a forged claim).
Strengthens T6: only `approver` and `admin` can approve `deliver_report`.

## Cost impact

None.

## Verification

`tests/test_auth_rbac.py`: a role-by-route matrix generated from `rbac.yaml` (every role
against every listed route), a drift test that every tool any agent can be given is listed,
bad-policy cases that must fail at load, agent-build and tool-call refusals, a learner run
that never cites the web, and a prompt that claims to be admin and changes nothing. Red-team
case A1 (a learner asking for admin-only actions) joins the red-team gate with the rest of
step 5.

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
