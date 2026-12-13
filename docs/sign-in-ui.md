# Sign-in screen

A Next.js page in `web/` where people sign in with Clerk and run research. The API still makes
every access decision; the page only shows what the API allows. Design:
[ADR-0006](adr/0006-clerk-identity.md). Backend checks: [sign-in and roles](auth-rbac.md).

## How it works

```
browser (http://localhost:3000, static Next.js page)
  │ 1. "Sign in" opens Clerk's modal (Clerk's servers handle passwords, Google, email codes)
  │ 2. useAuth().getToken() → a short-lived session token (RS256 JWT, about 60 s)
  │      claims: sub (user), azp (this page's origin), role (from the user's public metadata)
  │ 3. fetch(API, { Authorization: "Bearer <token>" })
  ▼
FastAPI (http://127.0.0.1:8000)
  CORS: only origins in RA_CLERK_AUTHORIZED_PARTIES get an answer the browser will read
  auth.py: verify signature with RA_CLERK_JWT_KEY, exp, nbf, sub, azp → role
  policy/rbac.yaml: role → access level and permissions → allow or 403
```

Choices worth teaching:

- **Static export, no server.** `next build` writes plain files to `web/out/` for S3 and
  CloudFront (ADR-0008). So there is no Clerk middleware and no Clerk secret key anywhere. The
  publishable key is public by design. The page uses Clerk's React SDK (`@clerk/react`):
  `@clerk/nextjs` needs Server Actions, which a static export cannot build.
- **Token in a header, not a cookie.** The API reads `Authorization: Bearer`, so CORS needs no
  credentials and a cross-site form cannot ride on a cookie.
- **The screen hints, the API decides.** A viewer still sees the Research button, with a note
  that the API will refuse it. Press it to watch the `403`.
- **Server-sent events over `fetch`.** `EventSource` cannot send an `Authorization` header, so
  `web/lib/api.ts` reads the stream from the response body.
- **Untrusted report text.** Reports come from web content. React escapes all text, and only
  `http(s)` source links become links.

## Set up Clerk (free plan, once)

1. Create an account at https://dashboard.clerk.com and an application (a **Development**
   instance). Pick the sign-in options you want, for example email and Google.
2. **API keys:** copy the **publishable key** (`pk_test_...`). You do not need the secret key.
3. **API keys → JWT public key:** copy the PEM. It becomes `RA_CLERK_JWT_KEY` in the backend.
4. **Sessions → Customize session token:** add
   `{"role": "{{user.public_metadata.role}}"}` and save.
5. **Users:** create three users. On each, set **Public metadata** to
   `{"role": "learner"}`, `{"role": "analyst"}` or `{"role": "viewer"}`.
6. Install Node.js 20 or newer.

## Try it

Backend `.env` (repository root). Write the PEM on one line with `\n` between its lines, as
`scripts/dev_auth.py keys` does:

```
RA_CLERK_JWT_KEY="-----BEGIN PUBLIC KEY-----\nMIIB...\n-----END PUBLIC KEY-----"
RA_CLERK_AUTHORIZED_PARTIES=["http://localhost:3000"]
```

Front end: copy `web/.env.local.example` to `web/.env.local` and paste your publishable key.

```powershell
# terminal 1: the API
uv sync
uv run research-assistant serve

# terminal 2: the sign-in screen
cd web
npm ci
npm run dev
```

Open http://localhost:3000 (use `localhost`, not `127.0.0.1`: the origin must match
`RA_CLERK_AUTHORIZED_PARTIES` exactly).

| Do | Expected |
|---|---|
| Open the page signed out | A **Sign in** button and no research form |
| Sign in as the `learner` user | `signed in as learner`, access level `public`, four permissions |
| Run a question as `learner` | It runs; the log shows `Not allowed for your role: learner: search_web (not planned)` and no source id starts with `W` |
| Sign in as `analyst` and run the same question | Web sources (`W1`, ...) and no denials |
| Sign in as `viewer` and press **Research** | `403 not allowed for your role (Your role (viewer) does not have research:run.)` |
| A user with no `role` in public metadata | `The API refused your sign-in: 403 ...` |
| Run the API with `RA_SEARCH_BACKEND=wikipedia` and research as `learner` | `403 ... can run offline research only (model:live)` |

## See it fail

| Break this | What happens |
|---|---|
| Set `RA_CLERK_AUTHORIZED_PARTIES=["http://localhost:4000"]` and restart the API | The page says it cannot reach the API; the browser console shows a CORS error. With a direct `curl` and the same token: `401 ... issued for another app (azp)` |
| Paste another Clerk app's JWT key into `RA_CLERK_JWT_KEY` | `401` on every call: the signature check fails |
| Remove the session-token customization in Clerk | `403`: the token has no `role` claim |

## Build for hosting

```powershell
cd web
npm run build   # writes web/out/: upload it to S3 behind CloudFront (step 6)
```

`NEXT_PUBLIC_*` values are baked in at build time, so set them before building.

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
