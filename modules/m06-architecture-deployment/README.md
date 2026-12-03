# M06 · Architecture, state, topology and deployment

`L06.1 · Guided build + design exercise · 3 h · Difficulty: medium · Best run: live (≈ ₹2) · Local model: Ollama · No key: scripted mode`

## Why this matters in production

"Multi-agent" says nothing about how many services you need. Most agent systems should
start as one well-structured process, and teams that split early pay in network hops,
partial failures and on-call pain. You also need to know your platform's limits (request
duration, filesystem, concurrency) before users find them for you.

## Learning objectives

1. Explain the app's layers and the **dependency-injection** seams (models, sources, settings) that make it testable.
2. Distinguish **agent topology**, **runtime topology** and **deployment topology**, and choose one for a given workload.
3. Serve the app over HTTP with **streaming** (SSE), protect a public demo (access token, rate limit, budgets) and deploy it to **Vercel**.
4. Model a **job lifecycle** for long-running work (the step after a single request).

## Prerequisites and setup

M05 complete. For deployment: a free Vercel account and the repo pushed to your GitHub.
Docker is optional.

## How to run this lab

This course is designed to be run against a real model. Set `RA_MODEL_PROVIDER=openai` (or `ollama`) as described in [docs/testing-modes.md](../../docs/testing-modes.md). Every lab also runs in **scripted mode** (a deterministic test double, no key needed), which shows the mechanics but is not evidence of model behaviour.

| Lab section | Best mode | Why |
|---|---|---|
| 1 Dependency injection | any | Construction only |
| 2 Serving and streaming | **live** | Realistic run times through the API |
| 3–4 Limits, job lifecycle | any | Configuration and design |
| 5 Deploy | scripted demo to check the deployment, then **live** with a token and cost cap | Never expose your key without both |

## Starter state

`exercise_m06.py`: `TokenBucket` and `next_state` are stubs.

## Tasks

1. **Architecture tour** (lab section 1): swap the model provider and a search provider without touching an agent.
2. **Serve and stream** (section 2): call the API in-process and parse the SSE stream; trip auth and the rate limit.
3. **Platform limits** (section 3): check your config against Vercel Hobby limits.
   *Done when* the lab's assertion passes and you can explain the `RA_RUN_TIMEOUT_S` margin.
4. **Deploy** following `docs/deployment/vercel.md` as a scripted demo to check the deployment, then in live mode with an access token and a low cost cap.
   *Done when* `/api/health` on your deployment shows the mode you intended.
5. **Implement** `TokenBucket` (a shared rate-limiter shape) and `next_state` (job lifecycle).
   *Done when* `uv run pytest modules/m06-architecture-deployment -m module` passes.
6. **Design exercise:** sketch topology B (job queue + worker) for 200 concurrent users with 3-minute runs. Mark what moves out of process (state, queue, delivery).

## Success criteria and autograder checks

- `TokenBucket` starts full, refills continuously at `refill_per_s` up to `capacity`, never goes negative, and uses only the injected clock.
- `next_state` allows exactly the documented transitions, raises `InvalidTransition` for anything else, and treats terminal states as final.

## Hints

- **H1:** `api.py::RateLimiter` (sliding window) is a different algorithm with the same job; `docs/architecture.md` has the topology table.
- **H2:** refill lazily: on each `allow()`, add `(now - last) * rate` tokens, cap at capacity, update `last`. Model transitions as a dict `{(state, event): new_state}`.
- **H3:** `if self.tokens >= cost: self.tokens -= cost; return True` after refilling.

## Stretch goals

- Run the Docker image locally: `docker build -t ra . && docker run -p 8000:8000 ra`.
- Replace the in-memory rate limiter with your `TokenBucket` and a per-client dictionary.

## Reflection questions

1. Which state in this app would be lost on a Vercel cold start, and which loss would a user notice?
2. When would you split the researcher agents into a separate service? What evidence would you want first?

## What this teaches about production

Start with one process and clean seams; move pieces out only when a measured limit forces
it. Know your platform's hard limits and design under them with margin. Protect anything
public that spends your money.

---

<!-- skillup-branding:start -->
## About the mentor

**Sanjay Negi** brings 23+ years of industry experience and helps experienced software engineers and technology leaders transition into high-value AI roles, including **AI Engineer**, **Forward Deployed Engineer**, and **GenAI Architect**. He has trained more than 1,100 experienced engineers.

<p align="center">
  <img src="../../docs/assets/SkillUpWithSanjay.png" alt="#SkillUpWithSanjay logo" width="60">
</p>

<p align="center">
  <strong>#SkillUpWithSanjay</strong><br>
  <a href="https://www.sanjaynegi.in" target="_blank" rel="noopener noreferrer">Website</a>
  &nbsp;&middot;&nbsp;
  <a href="https://www.linkedin.com/in/sanjay-negi-ai/" target="_blank" rel="noopener noreferrer">LinkedIn</a>
</p>
<!-- skillup-branding:end -->
