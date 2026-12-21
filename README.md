# Production Agentic AI with the OpenAI Agents SDK

**Build, evaluate, secure, deploy and operate an agentic AI application with the OpenAI Agents SDK.**

Most agent tutorials stop when the demo works. This one starts there. You build one
application, an **Engineering Research Assistant** that turns a technology question into a
cited research brief, and take it through the whole lifecycle: problem framing,
architecture, workflow patterns, evaluation, guardrails, deployment, observability and
release engineering.

Written for **experienced software engineers** moving into AI engineering, LLMOps and
forward-deployed roles.

> **One course in a series.** Each course in the series teaches the same production
> discipline (patterns, evals, guardrails, deployment, observability) through a different agent
> framework and a different project. This one: **OpenAI Agents SDK** × **Engineering Research
> Assistant**.

[![ci](https://github.com/deep-skills-network/openai-agents-sdk/actions/workflows/ci.yml/badge.svg)](https://github.com/deep-skills-network/openai-agents-sdk/actions/workflows/ci.yml)

---

## Why this course is different

| Typical agent course | This course |
|---|---|
| Starts with "make an agent" | Starts with "should this even be an agent?" |
| Feature tour of one framework | Workflow **patterns** first; the SDK is the implementation detail |
| Demos the happy path | Every module breaks something on purpose: silent failures, injected faults, regressions |
| "Looks good to me" | Versioned eval datasets, deterministic checks, a calibrated LLM judge, CI release gates |
| Tests against the live API, or not at all | Live model for learning; **recorded cassettes** and a **scripted test double** for deterministic CI, the way production teams test |
| Ends at a notebook | Ends with a deployed, observable, rollback-able service with an architecture record |

## What you will build

```mermaid
flowchart LR
  Q[Question] --> R{Router}
  R --> P[Planner]
  P --> W1[Web researcher]
  P --> W2[GitHub researcher]
  P --> W3[Papers researcher]
  W1 & W2 & W3 --> E[(Evidence<br/>with ids)]
  E --> WR[Writer]
  WR --> J{Evaluator}
  J -- revise --> WR
  J -- accept --> B[Cited brief]
```

Six interchangeable workflow patterns run the same task so you can **measure** the trade-offs:

| Workflow | Pattern | Who decides the steps |
|---|---|---|
| `single` | Augmented LLM | the model, inside one agent |
| `chain` | Prompt chaining | code, in a fixed sequence |
| `routing` | Routing | a classifier, then code |
| `parallel` | Parallelisation | code, concurrently, tolerating partial failure |
| `orchestrator` | Orchestrator-workers | a manager model (agents as tools) |
| `evaluator` | Evaluator-optimizer | code loop + reviewer model (**product default**) |

## Course map (self-paced)

| Module | Theme | You leave with |
|---|---|---|
| [M00](modules/m00-setup/) | Setup, repo tour, Pydantic and asyncio for agents | A working live environment, the test modes, primer self-check |
| [M01](modules/m01-first-agent/) | From business problem to first agent | Problem brief, your first SDK agent with loop handling, a traced run, a 5-case baseline |
| [M02](modules/m02-structured-chaining/) | Structured outputs, tools, prompt chaining, context | Typed pipeline with budgets enforced in code |
| [M03](modules/m03-workflow-patterns/) | Routing, parallelisation, orchestrator-workers, handoffs | Pattern comparison with measured cost and latency; two patterns you built with the SDK |
| [M04](modules/m04-evaluation/) | Evaluation engineering | Eval harness, calibrated judge, evaluator-optimizer loop |
| [M05](modules/m05-security-resilience/) | Guardrails, prompt injection, HITL, resilience | Threat model, red-team results, fault-tolerant runs |
| [M06](modules/m06-architecture-deployment/) | Architecture, state, topology, deployment | FastAPI + SSE service on Vercel, Docker image |
| [M07](modules/m07-observability/) | Observability, cost, latency, AgentOps | Traces, structured logs, SLIs, an incident investigation |
| [M08](modules/m08-production-readiness/) | Versioning, CI/CD gates, release, review | Eval-gated pipeline, runbook, architecture review |

Each module has a **lab notebook**, an **autograded exercise**, a **quiz** with explained
answers, and a **silent-failure case study** with a reveal.

## Quick start

You need [Git](https://git-scm.com/) and [uv](https://docs.astral.sh/uv/getting-started/installation/)
(uv installs Python 3.12 for you). Windows, macOS and Linux. New to uv, or want every step
explained? Follow **[docs/getting-started.md](docs/getting-started.md)** instead (20–30 min).

**1. Get the code and install it.** `uv sync` creates `.venv/` in the repo with the exact
dependency versions from `uv.lock`; `--all-groups` adds the test tools and notebook support.

```bash
git clone https://github.com/deep-skills-network/openai-agents-sdk.git
cd openai-agents-sdk
uv sync --all-groups
```

**2. Configure.** Copy the template, then edit `.env`: set `RA_MODEL_PROVIDER=openai` and your
`OPENAI_API_KEY` for live mode (or `ollama` for a free local model), and `RA_SEARCH_BACKEND=wikipedia`
(keyless) so searches hit the live web rather than canned fixtures. Leave it unchanged to start
in scripted mode, with no key needed. [Getting started](docs/getting-started.md#3-choose-a-mode-and-create-your-env) explains each mode.

```bash
cp .env.example .env              # Windows PowerShell: Copy-Item .env.example .env
```

**3. Check it works.** `uv run` runs a command inside the project's environment. The first
command lists the six workflow patterns (no model calls); the second runs one research request
and prints the brief, followed by its metrics: model, model calls, tokens, cost.

```bash
uv run research-assistant workflows
uv run research-assistant ask "Compare agent frameworks for production" --metrics
```

**4. Start the course.** Open the repo folder in **VS Code** (recommended; it offers the Python
and Jupyter extensions) and open `modules/m00-setup/lab.ipynb`, selecting the `.venv` kernel. Or
use **JupyterLab**:

```bash
uv run jupyter lab                # then open modules/m00-setup/lab.ipynb
```

**Also useful**

| Command | What it does |
|---|---|
| `uv run research-assistant serve` | Runs the app as a web service with a browser UI at http://127.0.0.1:8000 |
| `uv run pytest` | Runs the test suite and every module's autograder: deterministic, no network, no cost |
| `uv run pytest modules/m00-setup -m module` | Checks one module's exercise (`-m module` selects the autograder checks) |
| `uv run python -m evals.run --workflow all` | Runs the eval suite on all six patterns and writes a comparison report to `evals/reports/` |

## Live, replay and scripted

The same code runs in three modes, chosen in `.env` ([details](docs/testing-modes.md)):

| Mode | Model | Search | Use it for |
|---|---|---|---|
| **Live** (recommended for the course) | `openai` (`gpt-6-luna`*) or `ollama` | `tavily` (free tier) or `wikipedia` | learning how models behave; live evals; demos |
| **Replay** | cassette recorded from a live run | recorded | deterministic regression gates on real behaviour, no network |
| **Scripted** | deterministic test double | fixtures | unit/integration tests, fault injection, exploring before you have a key |

Budgets (`RA_MAX_COST_USD`, `RA_MAX_SEARCHES`, `RA_RUN_TIMEOUT_S`) are enforced in code on
every live run. Without a key, everything still runs in scripted mode; outputs then show the
mechanics, not model quality.

\* About $0.10 / $0.50 per 1M input/output tokens: OpenAI list price for `gpt-6-luna`, checked 2026-12-03. The OpenAI free API tier does
not include this model. Check current pricing before you run anything.

## Engineering practices you can copy

- **uv** with a committed lockfile; CI installs with `--locked`
- `ruff` + `pyright` + `pytest` (deterministic, no network), `pre-commit`
- Three test modes: live, cassette replay (VCR pattern) and a scripted test double
- Typed contracts between every stage (Pydantic); prompts versioned like code
- Budgets, deadlines and retries enforced in code, not prompts
- Untrusted-content handling, SSRF protection, human approval with idempotent side effects
- [Sign-in and roles](docs/auth-rbac.md): session tokens verified locally, five roles in a
  reviewed `policy/rbac.yaml`, checked at the API, agent build and tool call; a
  [Next.js sign-in screen](docs/sign-in-ui.md) with Clerk's free plan
- [Knowledge base filtered by access](docs/knowledge-base.md): tenant, access level and role
  applied before ranking; Postgres + pgvector with row-level security, or in memory with no
  database; the agents search it with `search_knowledge_base`, which takes only a query, and
  red-team cases F1 to F5 try to break the filter through the prompt and through the documents;
  each user can upload private notes that only they can search
- [Saved chats per user](docs/saved-chats.md): list, rename, delete and export your own chats;
  someone else's chat is a `404`, and row-level security isolates users in the database too
- Eval gate in CI on dev and held-out datasets, plus a [red-team gate](docs/red-team.md);
  manual bounded **live** eval workflow
- Structured logs with run ids, local span timing, optional OpenTelemetry export
- Multi-stage non-root Docker image; Vercel deployment with documented limits
- [Architecture](docs/architecture.md), [ADRs](docs/adr/), [threat model](docs/threat-model.md),
  [security scanning](docs/security-scanning.md), [red-team gate](docs/red-team.md),
  [sign-in and roles](docs/auth-rbac.md), [sign-in screen](docs/sign-in-ui.md),
  [knowledge base](docs/knowledge-base.md), [saved chats](docs/saved-chats.md),
  [design review](docs/design-review.md),
  [SLOs](docs/slos.md), [runbook](docs/runbook.md)

## Repository layout

```
src/research_assistant/   the application (reference solution)
  workflows/              the six patterns
  tools/                  free sources, safe fetch, evidence, delivery
  knowledge.py            knowledge base filtered by tenant, access level and role
  chats.py                saved chats per user (memory or Postgres)
  db.py                   shared Postgres helpers (connect, SET LOCAL, app role check)
  fixtures/kb/            made-up seed documents with access metadata
  llm/                    model factory: OpenAI, Ollama, cassette replay, scripted test double
policy/                   rbac.yaml: roles, permissions, tools and routes (reviewed like code)
infra/db/                 Postgres schema with row-level security (knowledge base, chats)
modules/                  self-paced course: labs, exercises, quizzes, case studies
evals/                    datasets, evaluators, thresholds, runner
tests/                    deterministic unit, integration, cassette and API tests
cassettes/                recorded live runs, replayed in CI
docs/                     architecture, ADRs, deployment, threat model, SLOs, runbook
public/                   web UI (served by FastAPI locally, by the CDN on Vercel)
web/                      Next.js sign-in screen with Clerk (static export, docs/sign-in-ui.md)
```

## Beyond this repository

This public repository is **Level 1** of a larger program. Level 2 turns the assistant into
a multi-tenant SaaS (authentication, quotas, subscriptions). Level 3 runs it on AWS with
Terraform, a queue-backed worker topology, OIDC-based CI/CD, continuous online evaluation and
incident game days. Mentored cohorts add live failure clinics, design reviews and interview
preparation. See [docs/roadmap.md](docs/roadmap.md).

## Licence

MIT for the code. Course text and exercises © 2026 Sanjay Negi.

---

<!-- skillup-branding:start -->
## About the mentor

**Sanjay Negi** brings 22+ years of industry experience and helps experienced software engineers and technology leaders transition into high-value AI roles, including **AI Engineer**, **Forward Deployed Engineer** and **GenAI Architect**. He has trained more than 1,100 experienced engineers.

<p align="center">
  <img src="https://raw.githubusercontent.com/deep-skills-network/course-hub/main/assets/brand/skillupwithsanjay.png" alt="SkillUp with Sanjay logo" width="60">
</p>

<p align="center"><strong>#SkillUpWithSanjay</strong></p>

<p align="center">
  <a href="https://sanjaynegi.in/programs/" target="_blank" rel="noopener noreferrer"><strong>Join the program</strong></a>
  &nbsp;&middot;&nbsp;
  <a href="https://www.sanjaynegi.in" target="_blank" rel="noopener noreferrer">Website</a>
  &nbsp;&middot;&nbsp;
  <a href="https://www.linkedin.com/in/sanjay-negi-ai/" target="_blank" rel="noopener noreferrer">LinkedIn</a>
</p>
<!-- skillup-branding:end -->
