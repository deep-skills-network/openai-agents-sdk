# M02 · Structured outputs, tools, prompt chaining and context

`L02.1 · Guided build · 2–3 h · Difficulty: medium · Best run: live (≈ ₹3) · Local model: Ollama · No key: scripted mode`

## Why this matters in production

Free-text hand-offs between agents fail silently: a downstream agent "understands"
something slightly wrong and nobody notices until a client does. Typed contracts make the
failure loud and local. Budgets written only in prompts are suggestions; the bill arrives
when a model ignores them. And every token you put in context costs money and attention,
so deciding what each agent sees is an engineering decision, not an afterthought.

## Learning objectives

1. Build a **prompt chain** (plan → research → write) with a Pydantic contract at every boundary.
2. Enforce budgets **in code** and show the difference from prompt-only limits.
3. Apply **context engineering**: decide what each agent sees, delimit untrusted data, and estimate the token cost.
4. Encode business rules in a schema with cross-field validation.

## Prerequisites and setup

M01 complete. Live mode configured in `.env`.

## How to run this lab

Open `lab.ipynb` in VS Code (select the `.venv` kernel) or JupyterLab (`uv run jupyter lab`); [docs/getting-started.md](../../docs/getting-started.md#5-open-a-lab-in-vs-code-or-jupyterlab) has the steps. The course is designed to be run against a real model: set `RA_MODEL_PROVIDER=openai` (or `ollama`) in the `.env` at the repo root. Every lab also runs in **scripted mode** (a deterministic test double, no key needed), which shows the mechanics but is not evidence of model behaviour. The lab's first cell prints which `.env` it loaded and which mode you're in.

| Lab section | Best mode | Why |
|---|---|---|
| 1–3 Planner, researchers, writer | **live** | Structured output compliance is model behaviour |
| 4 Budgets: prompt vs code | either | Scripted always over-plans (deterministic demo); live models often comply, and the code check still matters |
| 5–6 Context engineering, full chain | **live** | Token counts are real only live |

## Commands for this module

Run these from the repo root, in a terminal (VS Code: *Terminal → New Terminal*). `uv run` runs each command inside the project's environment; [docs/getting-started.md](../../docs/getting-started.md) explains the setup.

**Run the chain and watch the budget.** Runs the `chain` workflow (plan → research each task →
write) with metrics.

```bash
uv run research-assistant ask "Compare agent frameworks for production" --workflow chain --metrics
```

**You should see** a `!` warning such as `Planner proposed 7 searches; budget allows 5.
Truncating.` That's the budget enforced in code (lab section 4). Then one progress line per
search, the brief, and metrics with `"searches": 5`. A live model may propose fewer searches
and trigger no warning: the code check is there for when it doesn't.

**Change the budget for one run.** Any setting can be overridden for a single command with an
environment variable. This one cuts the search budget to 3:

```bash
RA_MAX_SEARCHES=3 uv run research-assistant ask "Compare agent frameworks for production" --metrics
```

On Windows PowerShell, set a variable for the session first, then run the command without the prefix: `$env:RA_MAX_SEARCHES="3"`, then `uv run …`; remove it afterwards with `Remove-Item Env:RA_MAX_SEARCHES`.

**You should see** `budget allows 3` in the warning, `"searches": 3` and fewer `"requests"` in the
metrics. Try it with 10 too (stretch goal): more searches mean more evidence, and a bigger writer
input that costs more.

**Check your exercise.** Runs this module's autograder: `-m module` selects the checks, and `-k` narrows them to the ones whose names contain a word. In VS Code you can run the same checks from the **Testing** panel.

```bash
uv run pytest modules/m02-structured-chaining -m module
uv run pytest modules/m02-structured-chaining -m module -k "recommendation"
uv run pytest modules/m02-structured-chaining -m module -k "enforce_plan"
```

The `-k` lines check one part at a time: `recommendation` for `Recommendation` (task 4); `enforce_plan` for `enforce_plan` (task 5).

**You should see** `skipped` for parts you haven't started, `passed` for parts that meet every rule, and for a failure a message naming the rule you missed.

## Starter state

`exercise_m02.py`: `Recommendation` (schema) and `enforce_plan` (budget + policy) are stubs.

## Tasks

1. **Walk the chain by hand** (lab sections 1–3): call planner, researcher and writer one at a time and inspect each typed output.
   *Done when* you can name the schema at each boundary.
2. **Watch the planner over-plan** (lab section 4) and find where the budget is enforced.
   *Done when* you can point to `RunBudget.allowed_searches` and explain why the prompt's `max_tasks` isn't enough.
3. **Context engineering** (lab section 5): measure the writer's input size and what's inside it.
   *Done when* you have estimated the writer's input cost at `gpt-6-luna` prices.
4. **Implement `Recommendation`**: at least two options, the chosen option must be one of them, confidence is low/medium/high, rationale at least 20 characters.
   *Done when* the `Recommendation` checks pass; task 5's command runs them with the rest.
5. **Implement `enforce_plan`**: keep only allowed sources, drop duplicate queries (case/whitespace-insensitive), keep order, cap at `max_tasks`.
   *Done when* `uv run pytest modules/m02-structured-chaining -m module` passes.

## Success criteria and autograder checks

- `Recommendation` rejects a choice outside the options, fewer than two options, unknown confidence, short rationale.
- `enforce_plan` filters sources before capping, de-duplicates normalised queries, preserves order, never exceeds the cap, and returns `[]` for a zero budget.

## Hints

- **H1:** `schemas.py` and `workflows/base.py::plan`.
- **H2:** `model_validator(mode="after")` for cross-field rules; `Field(min_length=..)`; `Literal[...]`. Normalise queries with `" ".join(q.lower().split())`.
- **H3:** loop over tasks; `continue` if source not allowed or normalised query already in a `seen` set; append; `break` at the cap.

## Stretch goals

- Add a per-source cap (for example at most two GitHub searches).
- Measure how writer input tokens grow with `RA_MAX_SEARCHES` from 3 to 10 and plot it.

## Reflection questions

1. Which failures does a schema catch that a prompt cannot, and which can it not catch at all?
2. Where else in this app is a limit stated in a prompt but enforced in code?

## What this teaches about production

Typed boundaries localise failures; code-enforced budgets bound cost and latency; and
deliberate context (what each agent sees, and how untrusted parts are marked) is cheaper,
faster and safer than "send everything".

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
