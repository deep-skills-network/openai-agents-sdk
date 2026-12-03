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

This course is designed to be run against a real model. Set `RA_MODEL_PROVIDER=openai` (or `ollama`) as described in [docs/testing-modes.md](../../docs/testing-modes.md). Every lab also runs in **scripted mode** (a deterministic test double, no key needed), which shows the mechanics but is not evidence of model behaviour.

| Lab section | Best mode | Why |
|---|---|---|
| 1 Versioning audit | any | Records and config |
| 2 Release gate | scripted (forced) | The PR gate runs on the scripted suite |
| 2b Cassettes | **record live once**, then replay | Gates on real model behaviour without paying per PR |
| 3–5 CI, release decision, runbook | any | Process and code |

## Starter state

`exercise_m08.py`: `release_decision` and `next_prompt_version` are stubs.

## Tasks

1. **Versioning audit** (lab section 1): find where each artifact's version lives, and what a run record tells you.
2. **Break the release** (section 2): run the gate against a faulty candidate and read the failure.
   *Done when* you can name the failing check and the case that caught it.
3. **CI walkthrough** (section 3): map each CI step to the failure it prevents.
4. **Implement** `release_decision` and `next_prompt_version`.
   *Done when* `uv run pytest modules/m08-production-readiness -m module` passes.
5. **Runbook and rollback** (section 4): rehearse the rollback steps in `docs/runbook.md` on your Vercel deployment.
6. **Architecture review:** prepare a 10-minute review of your deployment using the rubric. Self-assess with the model answer (enrolled learners) or present it to your mentor or pod.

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
