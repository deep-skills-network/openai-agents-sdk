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

Open `lab.ipynb` in VS Code (select the `.venv` kernel) or JupyterLab (`uv run jupyter lab`); [docs/getting-started.md](../../docs/getting-started.md#5-open-a-lab-in-vs-code-or-jupyterlab) has the steps. The course is designed to be run against a real model: set `RA_MODEL_PROVIDER=openai` (or `ollama`) in the `.env` at the repo root. Every lab also runs in **scripted mode** (a deterministic test double, no key needed), which shows the mechanics but is not evidence of model behaviour. The lab's first cell prints which `.env` it loaded and which mode you're in.

| Lab section | Best mode | Why |
|---|---|---|
| 1–2 Dataset, deterministic checks | either | Checks are code |
| 3 Compare patterns on the dev set | **live** (8-case sample) | Pass rates against a real model; scripted runs the full set |
| 4 LLM judge | **live** | Judge bias is a property of real models |
| 5–6 Calibration, error bars | any | Static labels and statistics |

## Commands for this module

Run these from the repo root, in a terminal (VS Code: *Terminal → New Terminal*). `uv run` runs each command inside the project's environment; [docs/getting-started.md](../../docs/getting-started.md) explains the setup.

**Compare all six patterns on the dev set (task 2).** Runs each of the 20 cases in
`evals/datasets/dev.jsonl` through every workflow, scores them with the deterministic checks and
writes a report. `--limit 5` runs only the first five cases, which is much cheaper in live mode.

```bash
uv run python -m evals.run --workflow all
uv run python -m evals.run --workflow all --limit 5
```

**You should see** a header with the mode, model and prompt version; a table with one row per
workflow (cases, pass rate, average cost, model calls, tokens, p95 duration); and a **Failed
cases** table naming the check that failed for each case and why. The report is saved to `evals/reports/latest.md`,
with a timestamped copy next to it.

**Add the LLM judge.** `--judge` also scores each brief with the judge model (relevance,
completeness, support). It adds a model call per case, so it costs more in live mode.

```bash
uv run python -m evals.run --workflow evaluator --judge --limit 5
```

**Run the release gate (task 6).** `--gate` compares the results with `evals/thresholds.toml` and
exits with an error if any threshold fails, which is how CI blocks a release. Without
`--workflow` it runs the gated workflow (`evaluator`). Run it on the held-out set too.

```bash
uv run python -m evals.run --gate
uv run python -m evals.run --gate --dataset heldout
```

**You should see** the report, then `Gate passed.`, or the list of thresholds that failed and a
non-zero exit code. After adding your own case to `dev.jsonl`, run the gate again.

**Check your exercise.** Runs this module's autograder: `-m module` selects the checks, and `-k` narrows them to the ones whose names contain a word. In VS Code you can run the same checks from the **Testing** panel.

```bash
uv run pytest modules/m04-evaluation -m module
uv run pytest modules/m04-evaluation -m module -k "missing_sections"
uv run pytest modules/m04-evaluation -m module -k "kappa"
uv run pytest modules/m04-evaluation -m module -k "wilson"
```

The `-k` lines check one part at a time: `missing_sections` for `missing_sections`; `kappa` for `cohen_kappa`; `wilson` for `wilson_interval`.

**You should see** `skipped` for parts you haven't started, `passed` for parts that meet every rule, and for a failure a message naming the rule you missed.

## Starter state

`exercise_m04.py`: `missing_sections`, `cohen_kappa`, `wilson_interval` are stubs.
`labels.csv` holds 20 human-vs-judge pass/fail labels (synthetic) for calibration.

## Tasks

1. **Inspect the dataset** (`evals/datasets/dev.jsonl`): categories, expected statuses, faults.
   *Done when* you can name three categories that only make sense in a production eval set.
2. **Compare all patterns**: `uv run python -m evals.run --workflow all` and read `evals/reports/latest.md`.
   *Done when* you can explain each failed case for `chain` and `single`.
3. **Run the judge** (lab section 4) and read its rationale. Note down how a judge from the same model family as the generator could share its errors.
   *Done when* you can name one bias the lab lists for judges and say how it could hide a bad brief.
4. **Implement** `missing_sections`, `cohen_kappa`, `wilson_interval`.
   *Done when* `uv run pytest modules/m04-evaluation -m module` passes.
5. **Calibrate** (lab section 5): compute raw agreement and kappa on `labels.csv` with your functions.
   *Done when* you can say whether you'd trust this judge as a release gate, and why.
6. **Add an eval case** to `dev.jsonl` for a failure you care about; re-run the gate.
   *Done when* after `uv run python -m evals.run --workflow all`, the `cases` column in `evals/reports/latest.md` is one higher, and you can say which workflows pass your case (a workflow that misses it lists it under **Failed cases**).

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
