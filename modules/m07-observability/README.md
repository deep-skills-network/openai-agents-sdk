# M07 · Observability, cost, latency and AgentOps

`L07.1 · Guided build + incident replay · 2–3 h · Difficulty: medium · Best run: live (≈ ₹12) · Local model: Ollama · No key: scripted mode`

## Why this matters in production

Agent systems fail quietly: costs creep, latency drifts, a source dies, quality erodes, and
every request still returns HTTP 200. Tracing alone doesn't fix that. You need logs you can
query, metrics you can alert on, traces you can drill into, and evals that sample real
traffic, all keyed by the same run id.

## Learning objectives

1. Read a run end to end through **structured logs**, **spans** and **run records**, joined by `run_id`.
2. Define **SLIs/SLOs** for an agent (success, degraded rate, p95 latency, cost per run, grounding) and compute them.
3. Attribute **cost and latency** to stages, and name the levers (fewer calls, smaller context, caching, routing, parallelism).
4. Export spans to an **open standard** (OpenTelemetry) and control what sensitive data traces contain.
5. Run an **incident investigation** from telemetry alone.

## Prerequisites and setup

M06 complete. Optional: `uv sync --extra otel` and any OTLP backend (for example Jaeger:
`docker run -p 16686:16686 -p 4318:4318 jaegertracing/all-in-one`, then `RA_OTEL_ENDPOINT=http://localhost:4318/v1/traces`).

## How to run this lab

This course is designed to be run against a real model. Set `RA_MODEL_PROVIDER=openai` (or `ollama`) as described in [docs/testing-modes.md](../../docs/testing-modes.md). Every lab also runs in **scripted mode** (a deterministic test double, no key needed), which shows the mechanics but is not evidence of model behaviour.

| Lab section | Best mode | Why |
|---|---|---|
| 1 One run, three views | **live** | Real token counts and durations |
| 2 Where time goes | **live** | Real span timings |
| 3 SLIs from a batch | either | Search faults work in both; live costs about ₹8 |
| 4 Cost model | **live** | Scripted token counts are a proxy |
| 5 Incident drill | either | Same faults, real or scripted model |

## Starter state

`exercise_m07.py`: `compute_slis` and `detect_regression` are stubs.

## Tasks

1. **One run, three views** (lab section 1): JSON log line, spans, stored run record.
2. **Where does the time go?** (section 2): per-span-type latency with simulated slow sources.
3. **SLIs from a batch** (section 3): 15 runs with a realistic fault mix.
4. **Cost model** (section 4): cost per run at `gpt-6-luna` list prices; find the biggest lever.
5. **Implement** `compute_slis` and `detect_regression`.
   *Done when* `uv run pytest modules/m07-observability -m module` passes.
6. **Incident drill** (section 5): baseline vs a "release" batch; use your `detect_regression` to raise the alarm.

## Success criteria and autograder checks

- `compute_slis` excludes `rejected` runs from success/latency SLIs (a correct refusal is not an outage), uses nearest-rank p95, and handles an empty or all-rejected batch.
- `detect_regression` flags cost and p95 increases beyond their percentage thresholds and success-rate drops beyond a number of percentage points, with readable messages.

## Hints

- **H1:** `docs/slos.md`; `evals/run.py::p95`.
- **H2:** nearest-rank p95: sort, take index `ceil(0.95 * n) - 1`.
- **H3:** `served = [r for r in records if r["status"] != "rejected"]`; guard `if not served`.

## Stretch goals

- Export spans to Jaeger with the `otel` extra and find the slowest span visually.
- Add a `run.finished` → CSV exporter and chart cost per run by workflow.

## Reflection questions

1. Which SLI would have caught the M01 case study (partial completion), and at what threshold?
2. What must never appear in traces or logs, and which setting in this repo controls it?

## What this teaches about production

Observability is a product requirement for agents, not an add-on. Decide your SLIs before
launch, log one structured event per run, keep traces vendor-neutral, keep secrets and
user data out of them, and alert on the silent signals (degraded rate, cost per run,
searches per run), not just errors.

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
