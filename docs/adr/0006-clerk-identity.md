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

- The UI moves to **Next.js** with `@clerk/nextjs` for sign-in.
- FastAPI verifies every request with `clerk-backend-api` `authenticate_request()`: RS256
  signature, expiry, and `authorized_parties` set to our UI origins. The PEM public key is
  configured so verification makes no network call.
- Clerk carries only identity: user id, organization, role name and access level (public
  metadata added to the session token). All authorization decisions happen in the backend
  (see ADR-0007).
- Requests without a valid token get 401; the shared access token stays only for local
  development and is refused when `RA_ENV=production`.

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

Tests for an expired token, a wrong `azp`, a tampered signature, a deleted user and a missing
role claim, each returning 401 or 403.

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
