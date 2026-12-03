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
| [M01](modules/m01-first-agent/) | From business problem to first agent | Problem brief, a traced tool-using agent, a 5-case baseline |
| [M02](modules/m02-structured-chaining/) | Structured outputs, tools, prompt chaining, context | Typed pipeline with budgets enforced in code |
| [M03](modules/m03-workflow-patterns/) | Routing, parallelisation, orchestrator-workers, handoffs | Pattern comparison with measured cost and latency |
| [M04](modules/m04-evaluation/) | Evaluation engineering | Eval harness, calibrated judge, evaluator-optimizer loop |
| [M05](modules/m05-security-resilience/) | Guardrails, prompt injection, HITL, resilience | Threat model, red-team results, fault-tolerant runs |
| [M06](modules/m06-architecture-deployment/) | Architecture, state, topology, deployment | FastAPI + SSE service on Vercel, Docker image |
| [M07](modules/m07-observability/) | Observability, cost, latency, AgentOps | Traces, structured logs, SLIs, an incident investigation |
| [M08](modules/m08-production-readiness/) | Versioning, CI/CD gates, release, review | Eval-gated pipeline, runbook, architecture review |

Each module has a **lab notebook**, an **autograded exercise**, a **quiz** with
misconception-based answers, and a **silent-failure case study** with a reveal.

## Quick start

Requires [uv](https://docs.astral.sh/uv/getting-started/installation/). Windows, macOS and Linux.

```bash
git clone https://github.com/deep-skills-network/openai-agents-sdk.git
cd openai-agents-sdk
uv sync --all-groups            # Python 3.12 + locked dependencies
cp .env.example .env            # set RA_MODEL_PROVIDER=openai + OPENAI_API_KEY (or ollama)
uv run research-assistant workflows
uv run research-assistant ask "Compare open-source agent frameworks for enterprise use" --workflow evaluator --metrics
uv run research-assistant serve  # web UI at http://127.0.0.1:8000
uv run pytest                    # deterministic test suite (no network)
uv run python -m evals.run --workflow all   # compare all six patterns
uv run jupyter lab modules/      # the labs
```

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
- Eval gate in CI on dev and held-out datasets; manual bounded **live** eval workflow
- Structured logs with run ids, local span timing, optional OpenTelemetry export
- Multi-stage non-root Docker image; Vercel deployment with documented limits
- [Architecture](docs/architecture.md), [ADRs](docs/adr/), [threat model](docs/threat-model.md),
  [SLOs](docs/slos.md), [runbook](docs/runbook.md)

## Repository layout

```
src/research_assistant/   the application (reference solution)
  workflows/              the six patterns
  tools/                  free sources, safe fetch, evidence, delivery
  llm/                    model factory: OpenAI, Ollama, cassette replay, scripted test double
modules/                  self-paced course: labs, exercises, quizzes, case studies
evals/                    datasets, evaluators, thresholds, runner
tests/                    deterministic unit, integration, cassette and API tests
cassettes/                recorded live runs, replayed in CI
docs/                     architecture, ADRs, deployment, threat model, SLOs, runbook
public/                   web UI (served by FastAPI locally, by the CDN on Vercel)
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

**Sanjay Negi** brings 23+ years of industry experience and helps experienced software engineers and technology leaders transition into high-value AI roles, including **AI Engineer**, **Forward Deployed Engineer**, and **GenAI Architect**. He has trained more than 1,100 experienced engineers.

<p align="center">
  <img src="docs/assets/SkillUpWithSanjay.png" alt="#SkillUpWithSanjay logo" width="60">
</p>

<p align="center">
  <strong>#SkillUpWithSanjay</strong><br>
  <a href="https://www.sanjaynegi.in" target="_blank" rel="noopener noreferrer">Website</a>
  &nbsp;&middot;&nbsp;
  <a href="https://www.linkedin.com/in/sanjay-negi-ai/" target="_blank" rel="noopener noreferrer">LinkedIn</a>
</p>
<!-- skillup-branding:end -->
