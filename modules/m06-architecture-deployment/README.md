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

Open `lab.ipynb` in VS Code (select the `.venv` kernel) or JupyterLab (`uv run jupyter lab`); [docs/getting-started.md](../../docs/getting-started.md#5-open-a-lab-in-vs-code-or-jupyterlab) has the steps. The course is designed to be run against a real model: set `RA_MODEL_PROVIDER=openai` (or `ollama`) in the `.env` at the repo root. Every lab also runs in **scripted mode** (a deterministic test double, no key needed), which shows the mechanics but is not evidence of model behaviour. The lab's first cell prints which `.env` it loaded and which mode you're in.

| Lab section | Best mode | Why |
|---|---|---|
| 1 Dependency injection | any | Construction only |
| 2 Serving and streaming | **live** | Realistic run times through the API |
| 3–4 Limits, job lifecycle | any | Configuration and design |
| 5 Deploy | scripted demo to check the deployment, then **live** with a token and cost cap | Never expose your key without both |

## Commands for this module

Run these from the repo root, in a terminal (VS Code: *Terminal → New Terminal*). `uv run` runs each command inside the project's environment; [docs/getting-started.md](../../docs/getting-started.md) explains the setup.

**Serve the app locally.** Starts the FastAPI service and the web UI. Leave it running and use a
second terminal for the next commands; stop it with Ctrl+C.

```bash
uv run research-assistant serve
```

**You should see** `Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)`. Open that
address for the web UI.

**Call the API.** The first command checks the service is up; the second starts a research run
and streams its progress as Server-Sent Events (`-N` stops curl buffering the stream). On
Windows, run these in Git Bash, or use the web UI instead.

```bash
curl -s http://127.0.0.1:8000/api/health
curl -N -X POST http://127.0.0.1:8000/api/research \
  -H "Content-Type: application/json" \
  -d '{"query":"Compare agent frameworks for production","workflow":"routing"}'
```

**You should see** for health: one JSON object with `"status":"ok"`, the prompt version and the
mode (`model_provider`, `auth_required`). For research: a series of `event: status` blocks, one
per progress message, ending with an `event: result` block that carries the whole outcome. That
stream is what the web UI renders. If you set `RA_ACCESS_TOKEN`, add
`-H "Authorization: Bearer <token>"` or you'll get HTTP 401.

**Build and run the container image (stretch goal).** Builds the same multi-stage image CI builds,
then runs it in scripted mode on port 8000 (needs Docker; stop `serve` first or change the port).

```bash
docker build -t research-assistant .
docker run --rm -p 8000:8000 -e RA_MODEL_PROVIDER=scripted research-assistant
```

**You should see** the build finish with the image tagged `research-assistant`, then the same
server log as `serve`; `/api/health` answers as above.

**Deploy (task 4).** Follow [docs/deployment/vercel.md](../../docs/deployment/vercel.md); it
explains each command, and how to check your deployment with the same `curl` calls against your
`*.vercel.app` URL.

**Check your exercise.** Runs this module's autograder: `-m module` selects the checks, and `-k` narrows them to the ones whose names contain a word. In VS Code you can run the same checks from the **Testing** panel.

```bash
uv run pytest modules/m06-architecture-deployment -m module
uv run pytest modules/m06-architecture-deployment -m module -k "bucket"
uv run pytest modules/m06-architecture-deployment -m module -k "transitions"
```

The `-k` lines check one part at a time: `bucket` for `TokenBucket`; `transitions` for `next_state`.

**You should see** `skipped` for parts you haven't started, `passed` for parts that meet every rule, and for a failure a message naming the rule you missed.

## Starter state

`exercise_m06.py`: `TokenBucket` and `next_state` are stubs.

## Tasks

1. **Architecture tour** (lab section 1): swap the model provider and a search provider without touching an agent.
   *Done when* the lab's custom search provider returns results and no agent code changed.
2. **Serve and stream** (section 2): call the API in-process and parse the SSE stream; trip auth and the rate limit.
   *Done when* you've seen the stream's progress events, a request refused for auth and a request refused by the rate limit.
3. **Platform limits** (section 3): check your config against Vercel Hobby limits.
   *Done when* the lab's assertion passes and you can explain the `RA_RUN_TIMEOUT_S` margin.
4. **Deploy** following `docs/deployment/vercel.md` as a scripted demo to check the deployment, then in live mode with an access token and a low cost cap.
   *Done when* `/api/health` on your deployment shows the mode you intended.
5. **Implement** `TokenBucket` (a shared rate-limiter shape) and `next_state` (job lifecycle).
   *Done when* `uv run pytest modules/m06-architecture-deployment -m module` passes.
6. **Design exercise:** sketch topology B (job queue + worker) for 200 concurrent users with 3-minute runs. Mark what moves out of process (state, queue, delivery).
   *Done when* your sketch answers each row of the lab's one-process versus topology B table (max run time, restarts, back-pressure, complexity). There is no model answer; M08's architecture review asks you to present this as your next step.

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
