# ADR-0006: Clerk for identity, the backend for every decision

- Status: proposed
- Date: 2026-12-13
- Approver: (pending design review)

## Context

The shared `RA_ACCESS_TOKEN` gives every caller the same identity, so we cannot show
per-user permissions, quotas or chat history. The roadmap names Clerk (free tier) for Level 2.

Facts checked on 2026-12-13 ([Clerk pricing](https://clerk.com/pricing),
[Clerk Python backend guide](https://clerk.com/articles/how-to-add-authentication-to-a-python-backend)):

- The free Hobby plan covers 50,000 monthly retained users per app, up to 3 social logins,
  organizations with Admin and Member roles plus custom permissions, and a fixed 7-day session.
- MFA, passkeys, custom roles, SSO and removing Clerk branding are paid.
- Clerk's sign-in components exist only in its frontend SDKs (React, Next.js, JavaScript,
  mobile). The Python SDK (`clerk-backend-api`) verifies tokens only. There is no Gradio support.

## Decision

- The UI moves to **Next.js** with Clerk's React SDK (`@clerk/react`) for sign-in.
- FastAPI verifies every request itself with PyJWT (`src/research_assistant/auth.py`), making
  the same checks as Clerk's `authenticate_request()`: RS256 signature only (so `alg: none`
  and HS256 key-confusion tokens fail), `exp`, `nbf`, `iat` and `sub` required, `azp` in our
  UI origins (`RA_CLERK_AUTHORIZED_PARTIES`), and `iss` when `RA_CLERK_ISSUER` is set. The
  PEM public key (`RA_CLERK_JWT_KEY`) is configured, so verification makes no network call.
  We chose PyJWT over `clerk-backend-api` because it was already in the lock file (through
  `mcp`), it keeps every check visible in one short file for teaching, and it lets tests sign
  tokens with locally generated keys.
- Clerk carries only identity: user id, organization and a role name (a custom session-token
  claim, `role` by default, filled from the user's public metadata). The access level and
  permissions come from `policy/rbac.yaml` alone; any such claim in the token is ignored. All
  authorization decisions happen in the backend (see ADR-0007).
- Requests without a valid token get 401 with `WWW-Authenticate: Bearer`; a valid token with
  a missing or unknown role gets 403. The shared access token stays only for local
  development (with the role `RA_DEV_ROLE`). Start-up fails when `RA_ENVIRONMENT=production`
  has no Clerk key or still sets `RA_ACCESS_TOKEN`, and when a Clerk key has no authorized
  parties.

- The sign-in screen (`web/`, [sign-in screen](../sign-in-ui.md)) is a Next.js **static
  export**, so S3 and CloudFront can serve it (ADR-0008). That means no Next.js server, no
  Clerk middleware and no Clerk secret key: only the publishable key, which is public by
  design. We use `@clerk/react`, not `@clerk/nextjs`, because the Next.js SDK's provider uses
  Server Actions, which a static export cannot build (found when the first CI build failed). Sign-in opens Clerk's modal; the page asks `useAuth().getToken()` for a fresh
  session token before each call and sends it as `Authorization: Bearer`. Hiding a control
  is only a hint; FastAPI decides.
- FastAPI allows cross-origin calls only from `RA_CLERK_AUTHORIZED_PARTIES` (the same list
  `azp` must match), for `GET`/`POST` with `Authorization` and `Content-Type`, and without
  credentials, since no cookie is used. Any other origin gets no CORS headers.

## Consequences

- Real identities make per-user quotas, saved chats and audit logs possible.
- The UI becomes a separate Node project; SSE uses `fetch` with a stream reader because
  `EventSource` cannot send an `Authorization` header.
- A Clerk outage blocks sign-in; the runbook gets an entry for it.

## Security impact

Adds threat-model row T9 (token forgery or misuse). Removes the shared-secret weakness in T4 and T7.

## Cost impact

Free at course scale. Production would add Clerk Pro (about $25 a month) for MFA.

## Verification

`tests/test_auth_rbac.py` signs tokens with a key pair generated in the test, then checks an
expired token, a token not valid yet, a wrong or missing `azp`, a missing `sub` or `exp`, a
token signed by another key, a role edited after signing, `alg: none`, HS256 signed with the
public key, an oversized token and a wrong issuer (all 401), and a missing or unknown role
(403). A deleted user is not checked: networkless verification cannot see it, so access ends
when the session token expires (Clerk's default lifetime is 60 seconds). The runbook covers
revoking a session in the Clerk dashboard. `test_cors_lets_only_the_sign_in_screen_in` checks
that only an authorized party gets CORS headers, and the `web` CI job builds the static export.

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
