# M08 · Production readiness: versioning, CI/CD gates, release and review

`L08.1 · Break-fix + design review · 3 h · Difficulty: medium · Best run: live (≈ ₹0–12) · Local model: Ollama · No key: scripted mode`

## Why this matters in production

Most agent incidents are change incidents: a prompt edit, a model swap, a dependency bump
or a "harmless" refactor. Code review and unit tests don't catch behaviour changes. Teams
that ship agents safely version everything that changes behaviour, gate releases on evals,
can roll back in minutes, and write down how to operate the system before they need it.

## Learning objectives

1. Version every behaviour-changing artifact (code, prompts, model, schemas, eval data, dependencies, deployment config).
2. Run the **eval gate** as a release gate, locally and in CI, and read its failure.
3. Make a **release decision** that weighs absolute thresholds and regression against a baseline.
4. Execute **rollback** and write a blameless **postmortem**.
5. Present the system in an **architecture review** using the rubric below.

## Prerequisites and setup

M07 complete. A GitHub fork of this repo if you want to see CI run.

## How to run this lab

Open `lab.ipynb` in VS Code (select the `.venv` kernel) or JupyterLab (`uv run jupyter lab`); [docs/getting-started.md](../../docs/getting-started.md#5-open-a-lab-in-vs-code-or-jupyterlab) has the steps. The course is designed to be run against a real model: set `RA_MODEL_PROVIDER=openai` (or `ollama`) in the `.env` at the repo root. Every lab also runs in **scripted mode** (a deterministic test double, no key needed), which shows the mechanics but is not evidence of model behaviour. The lab's first cell prints which `.env` it loaded and which mode you're in.

| Lab section | Best mode | Why |
|---|---|---|
| 1 Versioning audit | any | Records and config |
| 2 Release gate | scripted (forced) | The PR gate runs on the scripted suite |
| 2b Cassettes | **record live once**, then replay | Gates on real model behaviour without paying per PR |
| 3–5 CI, release decision, runbook | any | Process and code |

## Commands for this module

Run these from the repo root, in a terminal (VS Code: *Terminal → New Terminal*). `uv run` runs each command inside the project's environment; [docs/getting-started.md](../../docs/getting-started.md) explains the setup.

**Run the release gate, as CI does.** Runs the gated workflow on the dev and held-out sets and
exits non-zero if any threshold in `evals/thresholds.toml` fails.

```bash
uv run python -m evals.run --gate
uv run python -m evals.run --gate --dataset heldout
```

**You should see** each report end with `Gate passed.`, or with the failed thresholds and a
non-zero exit code (which is what fails the CI job).

**Record a cassette, then replay it (lab section 2b).** `--record` runs the eval cases in your
current mode and saves every model response and search result to a file. `--replay` re-runs them
from that file: no network, no cost, identical results. Recording in live mode costs about ₹10–20
for the evaluator on the dev set; add `--limit 5` to cut that.

```bash
uv run python -m evals.run --workflow evaluator --record cassettes/dev-evaluator.json --limit 5
uv run python -m evals.run --workflow evaluator --replay cassettes/dev-evaluator.json --gate --limit 5
```

**You should see** the same pass rate from both commands; the replay report's mode line says
`replay`. Now change a prompt in `prompts.py` (add a word to `WRITER`) and replay again: the gate
fails, and the Failed cases table says `Cassette replay miss: No recording for request 'writer:…'`
and asks you to re-record. That's the point: a behaviour change can't slip through unnoticed.
Undo your change afterwards.

**Run the whole local CI.** The same checks the CI workflow runs on every pull request, in order:
lint, format, types, tests, then the gate.

```bash
uv run ruff check . && uv run ruff format --check . && uv run pyright
uv run pytest
uv run python -m evals.run --gate
```

**You should see** `All checks passed!`, `… files already formatted`, `0 errors`, a pytest summary
with no failures, and `Gate passed.`.

**Check your exercise.** Runs this module's autograder: `-m module` selects the checks, and `-k` narrows them to the ones whose names contain a word. In VS Code you can run the same checks from the **Testing** panel.

```bash
uv run pytest modules/m08-production-readiness -m module
uv run pytest modules/m08-production-readiness -m module -k "ships or blocks or regression or zero"
uv run pytest modules/m08-production-readiness -m module -k "prompt_version"
```

The `-k` lines check one part at a time: `ships or blocks or regression or zero` for `release_decision`; `prompt_version` for `next_prompt_version`.

**You should see** `skipped` for parts you haven't started, `passed` for parts that meet every rule, and for a failure a message naming the rule you missed.

## Starter state

`exercise_m08.py`: `release_decision` and `next_prompt_version` are stubs.

## Tasks

1. **Versioning audit** (lab section 1): find where each artifact's version lives, and what a run record tells you.
   *Done when* you can say what a run id lets you reconstruct, and what it still doesn't.
2. **Break the release** (section 2): run the gate against a faulty candidate and read the failure.
   *Done when* you can name the failing check and the case that caught it.
3. **CI walkthrough** (section 3): map each CI step to the failure it prevents.
   *Done when* every step in `.github/workflows/ci.yml` has a failure next to it in your notes.
4. **Implement** `release_decision` and `next_prompt_version`.
   *Done when* `uv run pytest modules/m08-production-readiness -m module` passes.
5. **Runbook and rollback** (section 4): rehearse the rollback steps in `docs/runbook.md` on your Vercel deployment (from M06 task 4).
   *Done when* you've promoted the previous deployment, checked `/api/health` on it, and noted how long the rollback took.
6. **Architecture review:** prepare a 10-minute review of your deployment using the rubric. Score yourself with the rubric, then compare with the model answer below it (or present it to a mentor or peer).

## Success criteria and autograder checks

- `release_decision` blocks on low absolute pass rate, on pass-rate drops beyond tolerance and on cost increases beyond tolerance, returns every reason, and allows a clean candidate.
- `next_prompt_version` increments within the same month, resets on a new month, zero-pads the month and rejects malformed versions.

## Architecture review rubric (self-assessment)

| Criterion | 1 | 3 | 5 |
|---|---|---|---|
| Problem framing and solution choice | tech-first | reasoned | ladder-justified with cost data |
| Architecture clarity | unclear | clear | clear, with trade-offs and rejected alternatives |
| Evaluation rigour | anecdotal | offline evals | offline + live + calibrated judge, with error bars |
| Production readiness | demo | deployed | deployed + gate + rollback + runbook |
| Observability | logs only | SLIs | SLIs + alerts that catch the case-study faults |
| Security | none | basic | threat model + red-team results + approvals |
| Cost awareness | unknown | measured | measured per stage with levers identified |
| Communication | jargon | clear | clear, honest about limits, decision-ready |

<details>
<summary><strong>Model answer</strong>: what a 5 looks like for this app (open after you've scored yourself)</summary>

1. **Problem and rung (1 min).** "Engineers spend 2–4 hours on each framework comparison. The
   steps are known (route, plan, search, write, review), so this is a *workflow*, not a free
   agent. Rules can't read sources, and one LLM call can't search." Show the ladder from M01.
2. **Architecture (2 min).** One process, layered (`api → service → workflows → team → tools`),
   with seams for models and sources. Name a rejected alternative and why: "six microservices,
   rejected at 50 runs a day".
3. **Pattern choice with numbers (2 min).** Your M03/M04 table: pass rate, model calls, tokens and
   p95 per workflow, with Wilson intervals. "Evaluator-optimizer: +2 calls per run buys the
   sections check on comparative questions. Orchestrator rejected: higher variance, no quality gain."
4. **Evaluation (1 min).** Dev and held-out sets with edge-case categories, deterministic checks
   first, judge kappa from your calibration, the CI gate, and the bounded live eval before releases.
5. **Security (1 min).** Top threats and their controls: injection (delimit, rule, no side-effect
   tools), fabricated citations (fail closed), SSRF (URL guardrail), delivery (approval plus
   idempotency, and the exactly-once gap you know about).
6. **Operations (2 min).** SLIs with targets (success, degraded rate, p95, cost per run, per-source
   empty rate), which alert would have caught each case study, the rollback you rehearsed and how
   long it took, and the runbook.
7. **Limits and next step (1 min).** "300 s platform limit and ephemeral `/tmp`; next is topology B
   (queue + worker) and an external run store." Say what you would *not* build yet, and why.

What separates a 3 from a 5: every claim comes with a number or an artefact (eval report, trace,
alert rule), rejected alternatives are named, and the limits are stated before anyone asks.

</details>

## Hints

- **H1:** `evals/run.py::gate`, `prompts.PROMPT_VERSION`.
- **H2:** collect reasons in a list; the decision is `not reasons`. Parse the version with `str.split(".")` and validate parts.
- **H3:** `drop = (baseline_pass - candidate_pass) * 100`; month string `f"{today.month:02d}"`.

## Stretch goals

- Add a **canary**: route 10% of traffic to the candidate prompt version and compare SLIs (design on paper; Level 3 implements it).
- Add `pip-audit` to CI.

## Reflection questions

1. Which change in your last real project would this gate have caught?
2. What would you need before letting a coding agent open PRs that change prompts?

## What this teaches about production

A release is a behaviour change, not just a code change. Gate it on evals, version
everything, keep rollback cheap, and make operating knowledge explicit. This is the
habit that lets a team move fast on an AI product without surprising its users.

## What's next

Level 2 (SaaS: authentication, tenancy, quotas, subscriptions) and Level 3 (AWS,
Terraform, queue-backed workers, OIDC CI/CD, continuous online evaluation, game days)
build on this exact codebase. See `docs/roadmap.md`.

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
