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

M06 complete. Optional: Docker, to export traces to Jaeger (see
[Commands for this module](#commands-for-this-module)).

## How to run this lab

Open `lab.ipynb` in VS Code (select the `.venv` kernel) or JupyterLab (`uv run jupyter lab`); [docs/getting-started.md](../../docs/getting-started.md#5-open-a-lab-in-vs-code-or-jupyterlab) has the steps. The course is designed to be run against a real model: set `RA_MODEL_PROVIDER=openai` (or `ollama`) in the `.env` at the repo root. Every lab also runs in **scripted mode** (a deterministic test double, no key needed), which shows the mechanics but is not evidence of model behaviour. The lab's first cell prints which `.env` it loaded and which mode you're in.

| Lab section | Best mode | Why |
|---|---|---|
| 1 One run, three views | **live** | Real token counts and durations |
| 2 Where time goes | **live** | Real span timings |
| 3 SLIs from a batch | either | Search faults work in both; live costs about ₹8 |
| 4 Cost model | **live** | Scripted token counts are a proxy |
| 5 Incident drill | either | Same faults, real or scripted model |

## Commands for this module

Run these from the repo root, in a terminal (VS Code: *Terminal → New Terminal*). `uv run` runs each command inside the project's environment; [docs/getting-started.md](../../docs/getting-started.md) explains the setup.

**See the structured log for one run.** With JSON logs on, every run ends with one `run.finished`
log line: the run's id, workflow, status, model calls, tokens, cost and duration, ready for a log
store to index.

```bash
RA_LOG_JSON=true RA_LOG_LEVEL=INFO uv run research-assistant ask "Compare agent frameworks"
```

On Windows PowerShell, set both variables first (`$env:RA_LOG_JSON="true"`,
`$env:RA_LOG_LEVEL="INFO"`), run the command, then remove them with `Remove-Item`.

**You should see** among the output a single-line JSON object containing `"event": "run.finished"`
and the same `run_id` the progress lines printed. That id joins this log line to the run's trace
and its stored record (lab section 1).

**Optional: export traces to Jaeger.** Install the OpenTelemetry extra, start Jaeger (needs
Docker; this is the current Jaeger v2 image, checked 2026-12-04), and point the app at it.
Keep `--all-groups`: a plain `uv sync --extra otel` would remove the notebook and test tools.

```bash
uv sync --all-groups --extra otel
docker run --rm -p 16686:16686 -p 4318:4318 cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
```

Then set `RA_OTEL_ENDPOINT=http://localhost:4318/v1/traces` in `.env`, run any `ask` command, and
open http://localhost:16686. **You should see** a trace for each run, with nested spans for the
workflow, each agent, each model call and each tool call.

**Check your exercise.** Runs this module's autograder: `-m module` selects the checks, and `-k` narrows them to the ones whose names contain a word. In VS Code you can run the same checks from the **Testing** panel.

```bash
uv run pytest modules/m07-observability -m module
uv run pytest modules/m07-observability -m module -k "slis or p95 or empty"
uv run pytest modules/m07-observability -m module -k "regression"
```

The `-k` lines check one part at a time: `slis or p95 or empty` for `compute_slis`; `regression` for `detect_regression`.

**You should see** `skipped` for parts you haven't started, `passed` for parts that meet every rule, and for a failure a message naming the rule you missed.

## Starter state

`exercise_m07.py`: `compute_slis` and `detect_regression` are stubs.

## Tasks

1. **One run, three views** (lab section 1): JSON log line, spans, stored run record.
   *Done when* you can find the same run id in all three views.
2. **Where does the time go?** (section 2): per-span-type latency with simulated slow sources.
   *Done when* you can name the leaf span type that takes most of the wall time, and why parent spans overlap their children.
3. **SLIs from a batch** (section 3): 15 runs with a realistic fault mix.
   *Done when* the lab prints SLIs from your `compute_slis` (task 5) and you've decided whether rejected and `degraded` runs count against success.
4. **Cost model** (section 4): cost per run at `gpt-6-luna` list prices; find the biggest lever.
   *Done when* you can name the stage that spends the most and the lever you'd pull first.
5. **Implement** `compute_slis` and `detect_regression`.
   *Done when* `uv run pytest modules/m07-observability -m module` passes.
6. **Incident drill** (section 5): baseline vs a "release" batch; use your `detect_regression` to raise the alarm.
   *Done when* `detect_regression` flags the release batch and you can name the SLI that moved while success rate stayed green.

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
