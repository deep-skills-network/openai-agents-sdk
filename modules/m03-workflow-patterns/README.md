# M03 · Workflow patterns: routing, parallelisation, orchestrator-workers, handoffs

`L03.1 · Comparison lab · 4–5 h · Difficulty: medium · Best run: live (≈ ₹8) · Local model: Ollama · No key: scripted mode`

## Why this matters in production

"Multi-agent" is often a cost multiplier looking for a problem. Each pattern buys something
specific (lower latency, cheaper routing, flexible decomposition, a quality loop, a steadier
judgement) and costs something specific (tokens, debuggability, predictability). Senior
engineers pick patterns by measuring, not by fashion, and can explain each one's failure
mode before it happens.

## Learning objectives

1. Place the six patterns on the spectrum of **who decides the steps**, and state what each buys, costs and how it fails.
2. Read how each pattern is built from the same shared steps, and build two yourself with the SDK.
3. Measure each pattern on the same task: model calls, tokens, searches, latency; predict call counts from structure.
4. Use **parallelisation** in both forms: sectioning for latency, voting for confidence.
5. Choose between **agents as tools** and **handoffs**, and run both.
6. Choose the cheapest adequate router (rules before a model).

## Where the theory is

The lab is the textbook for this module. Section 1 covers all six patterns (mechanism,
what each buys and costs, how each fails), agents as tools vs handoffs, and how to predict
cost from structure. Sections 4–7 each open with the concept before the code, every 🔮
prediction has a collapsed answer, and section 8 has a pattern-selection guide, a recap
and recall questions.

## Prerequisites and setup

M02 complete. Live mode configured in `.env`.

## How to run this lab

Open `lab.ipynb` in VS Code (select the `.venv` kernel) or JupyterLab (`uv run jupyter lab`); [docs/getting-started.md](../../docs/getting-started.md#5-open-a-lab-in-vs-code-or-jupyterlab) has the steps. The course is designed to be run against a real model: set `RA_MODEL_PROVIDER=openai` (or `ollama`) in the `.env` at the repo root. Every lab also runs in **scripted mode** (a deterministic test double, no key needed), which shows the mechanics but is not evidence of model behaviour. The lab's first cell prints which `.env` it loaded and which mode you're in.

| Lab section | Best mode | Why |
|---|---|---|
| 1–2 Concepts, reading the code | any | No model calls |
| 3 Six patterns compared | **live** | Turn counts and variance are model behaviour |
| 4 Routing | **live** | Routing quality is model behaviour |
| 5 Parallelisation | either | Scripted adds a fixed 200 ms per search, so the latency arithmetic is exact; live shows real network time |
| 6–7 Orchestrator, handoffs | **live** | The manager's and triage agent's choices are model behaviour |

## Commands for this module

Run these from the repo root, in a terminal (VS Code: *Terminal → New Terminal*). `uv run` runs each command inside the project's environment; [docs/getting-started.md](../../docs/getting-started.md) explains the setup.

**Run one pattern at a time.** The same question through different workflows; compare the
metrics. Swap `routing` for `chain`, `parallel`, `orchestrator`, `evaluator` or `single`.

```bash
uv run research-assistant ask "Compare open-source agent frameworks for enterprise use" --workflow routing --metrics
```

**You should see** progress lines that show the pattern at work (`Routed to: web, github` for
routing, `Reviewer: revise` then `Revising (round 1)` for evaluator, …), the brief, and metrics.
Compare `"requests"` (model calls) and `"duration_s"` across workflows; lab section 3 does this for
all six at once.

**Compare patterns on the whole eval set (stretch goal).** Runs every dev eval case through the
named workflows and writes a comparison report. You'll use this properly in M04.

```bash
uv run python -m evals.run --workflow routing,parallel
```

**You should see** a Markdown table with one row per workflow (pass rate, cost, model calls,
tokens, p95 duration) and a table of failed cases. The same report is saved to `evals/reports/latest.md`.
After registering your `RulesRouting` in `WORKFLOWS`, run it with `--workflow routing,rules_routing`.

**Check your exercise.** Runs this module's autograder: `-m module` selects the checks, and `-k` narrows them to the ones whose names contain a word. In VS Code you can run the same checks from the **Testing** panel.

```bash
uv run pytest modules/m03-workflow-patterns -m module
uv run pytest modules/m03-workflow-patterns -m module -k "route_by_rules or vote_"
uv run pytest modules/m03-workflow-patterns -m module -k "rules_routing"
uv run pytest modules/m03-workflow-patterns -m module -k "review_with_votes"
```

The `-k` lines check one part at a time: `route_by_rules or vote_` for Parts A and B; `rules_routing` for Part C; `review_with_votes` for Part D.

**You should see** `skipped` for parts you haven't started, `passed` for parts that meet every rule, and for a failure a message naming the rule you missed.

## Starter state

`exercise_m03.py` has four parts, all stubs: A `route_by_rules`; B `vote`; C `RulesRouting`
(a workflow class); D `review_with_votes`. Parts C and D use the SDK through the app's run
context; the autograder runs them against the scripted test double, so they need no key.

## Tasks

1. **Concepts first** (lab section 1). *Done when* you can place each pattern on the spectrum and name its failure mode without looking.
2. **Read the code** (section 2): `PromptChain.run`, `Parallel.run`, `research_parallel`, then `Routing` and `EvaluatorOptimizer` in `workflows/patterns.py`.
   *Done when* you can say in one sentence how each pattern differs from the chain.
3. **Measure all six** (section 3). *Done when* your predicted call counts match, or you can explain why they don't (live runs vary).
4. **Routing and parallelisation** (sections 4–5). *Done when* you can predict parallel latency from the concurrency limit, and say when a router pays for itself.
5. **Orchestrator and handoffs** (sections 6–7). *Done when* you can explain where control goes in each, and the mixed-request failure in section 7.
6. **Parts A–B:** `route_by_rules` and `vote`. *Done when* `-k "route_by_rules or vote_"` passes.
7. **Part C:** `RulesRouting`, the routing workflow with your free router. *Done when* `-k rules_routing` passes.
8. **Part D:** `review_with_votes`, n concurrent reviewers and a vote. *Done when* all M03 checks pass:
   `uv run pytest modules/m03-workflow-patterns -m module`.

## Success criteria and autograder checks

- `route_by_rules` always includes web, adds github/papers on keywords, has no duplicates, keeps the order web, github, papers.
- `vote` returns the majority verdict (ties → `revise`), the rounded mean score, and issues ordered by how many reviewers raised them.
- `RulesRouting.run` makes **no** router model call, runs planner → researchers → writer, and searches only the sources your rules chose.
- `review_with_votes` runs exactly n evaluator agents through `ctx.run_agent`, **concurrently** (three 0.2 s reviews must finish in under 0.45 s), returns the voted `Critique`, and rejects n < 1.

Every check prints which rule you missed when it fails.

## Hints

- **H1 (where to look):** `workflows/patterns.py` (`Routing.run`, `critique_report`), `workflows/base.py` (`plan`, `research_parallel`, `write`), `schemas.Critique`.
- **H2 (mechanism):** `collections.Counter` for verdicts and issues; `Counter.most_common()` keeps first-seen order for equal counts. For Part C, copy `Routing.run` and replace the `route` call. For Part D, build the reviewer input once, then `asyncio.gather` n calls to `ctx.run_agent(team.evaluator(ctx.models), payload)`.
- **H3 (near-solution):** `verdict = "accept" if accepts > len(c) / 2 else "revise"`; `score = round(mean(scores))`; `issues = [i for i, _ in Counter(all_issues).most_common(8)]`. Part D: `results = await asyncio.gather(*(ctx.run_agent(agent, payload) for _ in range(n)))`, then `vote([r.final_output for r in results])`.

## Stretch goals

- Register `RulesRouting` in `WORKFLOWS` and run `uv run python -m evals.run --workflow routing,rules_routing`. Compare pass rate and cost. Does the model router earn its call?
- Use `review_with_votes` inside a copy of `EvaluatorOptimizer` and measure on the eval suite whether three reviewers are worth 3× the review cost (live mode).
- Let the Billing Desk in lab section 7 hand off onward to the Technical Desk, and test it with a mixed request.

## Reflection questions

1. Parallelisation vs orchestrator-workers: who decides the subtasks in each, and what does that mean for testing?
2. When would handoffs be the right choice in a product you've worked on, and what would you put in the eval set to catch a wrong handoff?
3. Your manager agent's cost per run varies 3× between runs of the same question. Is that a bug? What would you measure before deciding?

## What this teaches about production

Patterns are trade-offs you can measure. Routing saves cost only if the router is cheaper
than what it skips. Parallelism cuts latency but multiplies concurrent load on free-tier
APIs. Voting buys confidence only as far as the voters' errors are independent. Autonomy
buys flexibility with variance. Your eval table, not a diagram, decides.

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
