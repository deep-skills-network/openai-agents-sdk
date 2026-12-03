# M04 · Evaluation engineering

`L04.1 · Comparison lab · 3–4 h · Difficulty: medium-hard · Best run: live (≈ ₹15) · Local model: Ollama · No key: scripted mode`

## Why this matters in production

Agent failures are mostly silent: HTTP 200, plausible prose, wrong answer. Without evals
you can't tell whether a prompt change, model upgrade or new agent made things better or
worse. You find out from a client. Evaluation is the engineering discipline that turns
"looks good to me" into a release decision.

## Learning objectives

1. Distinguish **testing, evaluation, guardrails and observability**, and say which question each answers.
2. Build and version an **eval dataset** with edge cases and a **held-out** split.
3. Combine **deterministic evaluators** with an **LLM judge**, and **calibrate** the judge against human labels (Cohen's kappa).
4. Run the **evaluator-optimizer** pattern and measure whether its extra cost buys quality.
5. Decide whether a measured difference is real, using **confidence intervals**.

## Prerequisites and setup

M03 complete. Live judge runs cost tokens: use `--limit` and a low `RA_MAX_COST_USD`.

## How to run this lab

This course is designed to be run against a real model. Set `RA_MODEL_PROVIDER=openai` (or `ollama`) as described in [docs/testing-modes.md](../../docs/testing-modes.md). Every lab also runs in **scripted mode** (a deterministic test double, no key needed), which shows the mechanics but is not evidence of model behaviour.

| Lab section | Best mode | Why |
|---|---|---|
| 1–2 Dataset, deterministic checks | either | Checks are code |
| 3 Compare patterns on the dev set | **live** (8-case sample) | Pass rates against a real model; scripted runs the full set |
| 4 LLM judge | **live** | Judge bias is a property of real models |
| 5–6 Calibration, error bars | any | Static labels and statistics |

## Starter state

`exercise_m04.py`: `missing_sections`, `cohen_kappa`, `wilson_interval` are stubs.
`labels.csv` holds 20 human-vs-judge pass/fail labels (synthetic) for calibration.

## Tasks

1. **Inspect the dataset** (`evals/datasets/dev.jsonl`): categories, expected statuses, faults.
   *Done when* you can name three categories that only make sense in a production eval set.
2. **Compare all patterns**: `uv run python -m evals.run --workflow all` and read `evals/reports/latest.md`.
   *Done when* you can explain each failed case for `chain` and `single`.
3. **Run the judge** (lab section 4) and read its rationale. Discuss correlated errors.
4. **Implement** `missing_sections`, `cohen_kappa`, `wilson_interval`.
   *Done when* `uv run pytest modules/m04-evaluation -m module` passes.
5. **Calibrate** (lab section 5): compute raw agreement and kappa on `labels.csv` with your functions.
   *Done when* you can say whether you'd trust this judge as a release gate, and why.
6. **Add an eval case** to `dev.jsonl` for a failure you care about; re-run the gate.

## Success criteria and autograder checks

- `missing_sections` is case-insensitive and preserves the order of required sections.
- `cohen_kappa` matches the textbook value on reference data, handles perfect agreement (1.0) and raises on length mismatch.
- `wilson_interval` matches reference values within 0.001 and stays within [0, 1] at 0/n and n/n.

## Hints

- **H1:** `evals/evaluators.py` for the check style; any statistics text for kappa and Wilson.
- **H2:** kappa = (p_o − p_e) / (1 − p_e), where p_e is computed from each rater's marginal "pass" rate. Wilson: centre = (p + z²/2n)/(1 + z²/n), half-width = z·√(p(1−p)/n + z²/4n²)/(1 + z²/n).
- **H3:** p_e = p_a·p_b + (1−p_a)(1−p_b). If p_e == 1, return 1.0.

## Stretch goals

- Add a **pairwise** evaluator: ask the judge which of two briefs is better, and randomise order to detect position bias.
- Add a **trajectory** check: for the `orchestrator` workflow, assert `write_report` is called exactly once.

## Reflection questions

1. Why must the held-out set never be used while tuning prompts?
2. Your judge and generator are the same model family. Which errors will they share?

## What this teaches about production

Evals are the release gate for behaviour, the way tests are for code. They must be
versioned, include ugly edge cases, use cheap deterministic checks first, and come with
error bars. A judge you haven't calibrated is an opinion, not a measurement.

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
