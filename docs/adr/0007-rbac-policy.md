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
| `learner` | public | `research:run` (scripted or cheapest model), `chats:write:own` |
| `analyst` | internal | `model:live`, `source:web`, `read_page` |
| `approver` | internal | `report:approve` |
| `admin` | confidential | `kb:ingest`, `runs:read:all`, `audit:read`, `evals:run` |

Each role includes the permissions of the roles above it. Enforcement happens three times:

1. **API:** a `require("<permission>")` FastAPI dependency per route.
2. **Agent build:** agents receive only the tools the role allows.
3. **Tool call:** each tool checks the principal in the run context again before acting.

Deny by default: an unknown role or missing claim is refused. The model never sees or sets
roles; "act as admin" in a prompt changes nothing.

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

The role-by-tool matrix test, plus red-team case A1 (a learner asking for admin-only actions).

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
