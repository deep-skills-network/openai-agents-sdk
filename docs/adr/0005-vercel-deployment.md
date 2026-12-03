# ADR-0005: Vercel (Hobby) for the public demo

- Status: accepted
- Date: 2026-12-03

## Context

We need a free, low-ops public demo. Hugging Face free CPU Spaces were reported unavailable
to new free accounts from mid-2026 (community reports; unofficial). Vercel's Hobby plan runs
FastAPI with zero configuration.

## Facts verified on 2026-12-03 ([Vercel docs](https://vercel.com/docs/functions/limitations))

- Max function duration on Hobby: 300 s (default and maximum, with Fluid compute).
- Python bundle limit: 500 MB uncompressed. Memory: 2 GB / 1 vCPU on Hobby.
- Response body limit 4.5 MB except for streamed responses.
- `public/` is served from the CDN; FastAPI is discovered at `app.py`.
- Hobby includes 4 active-CPU hours, 360 GB-hours of memory and 1M invocations per month,
  and keeps **runtime logs for 1 hour** ([Hobby plan](https://vercel.com/docs/plans/hobby)).
  Waiting on model and search APIs doesn't count as active CPU.
- **Unverified:** Vercel's fair-use terms are widely understood to limit Hobby to
  non-commercial use, but the docs pages above don't say so explicitly. Check the
  [Terms](https://vercel.com/terms) before you charge anyone money.

## Decision

Deploy the FastAPI app as one Vercel function with SSE streaming. Keep runs under
`RA_RUN_TIMEOUT_S=240`. Require `RA_ACCESS_TOKEN` on any public deployment.

## Consequences

- Filesystem is ephemeral (`/tmp` only): run records and sessions don't persist across
  instances. Fine for a demo; Level 2 moves them to a managed database.
- In-memory rate limiting is per instance, so it's approximate.
- Long or resumable jobs need a queue and worker (Level 3), not a longer timeout.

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
