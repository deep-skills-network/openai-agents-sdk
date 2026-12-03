# Roadmap: from teaching project to product

This repository is **Level 1**: a production-shaped single-service application. The same
codebase evolves through two follow-up levels, each delivered as reviewed pull requests.

## Level 1 — Agentic AI solution engineering (this repo)

Design, implement, evaluate, harden, deploy and observe an agentic application with the
OpenAI Agents SDK. Deployed to Vercel (Hobby) as a single function.

## Level 2 — Agentic AI SaaS engineering (follow-up PRs)

- Authentication with Clerk (free tier); authN, authZ and entitlements kept as three separate concerns.
- Per-user quotas and usage metering backed by a managed Postgres.
- Persistent sessions and run history per tenant, row-level isolation.
- Subscription plans (entitlements service; payment provider integration).
- Replace the shared access token with real identities; move rate limiting to a shared store.

## Level 3 — Cloud deployment and AgentOps (follow-up PRs)

- Container image (already in `Dockerfile`) deployed to AWS (ECS Fargate or similar).
- Terraform for networking, queue (SQS), workers, secrets (Secrets Manager), database, logging.
- GitHub Actions with OIDC federation to AWS: no long-lived cloud keys.
- Queue-backed job topology: submit → job id → worker → progress → result; DLQ and retries.
- Continuous evaluation: sampled production runs scored online; failures become eval cases.
- Dashboards and alerts on the SLIs in [slos.md](slos.md); incident game days.

`infra/` holds the placeholders for Level 3.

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
