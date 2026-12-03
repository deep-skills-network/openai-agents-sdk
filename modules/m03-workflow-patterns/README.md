# M03 · Workflow patterns: routing, parallelisation, orchestrator-workers

`L03.1 · Comparison lab · 3 h · Difficulty: medium · Best run: live (≈ ₹8) · Local model: Ollama · No key: scripted mode`

## Why this matters in production

"Multi-agent" is often a cost multiplier looking for a problem. Each pattern buys something
specific (lower latency, cheaper routing, flexible decomposition, a quality loop) and costs
something specific (tokens, debuggability, predictability). Senior engineers pick patterns
by measuring, not by fashion.

## Learning objectives

1. Implement and explain **routing**, **parallelisation** (sectioning and voting) and **orchestrator-workers**.
2. Measure each pattern on the same task: model calls, tokens, searches, latency.
3. Explain when **agents-as-tools** beat **handoffs**, and why this app avoids handoffs.
4. Choose the cheapest adequate router (rules before an LLM).

## Prerequisites and setup

M02 complete. Live mode configured in `.env`.

## How to run this lab

This course is designed to be run against a real model. Set `RA_MODEL_PROVIDER=openai` (or `ollama`) as described in [docs/testing-modes.md](../../docs/testing-modes.md). Every lab also runs in **scripted mode** (a deterministic test double, no key needed), which shows the mechanics but is not evidence of model behaviour.

| Lab section | Best mode | Why |
|---|---|---|
| 1 Six patterns compared | **live** | Calls, tokens and quality differences are what you're measuring |
| 2 Routing | **live** | Classification is model judgement |
| 3 Parallel vs sequential | either | Scripted simulates 200 ms searches; live shows real network latency |
| 4 Orchestrator-workers | **live** | Which specialists the manager calls is model behaviour |

## Starter state

`exercise_m03.py`: `route_by_rules` and `vote` are stubs.

## Tasks

1. **Run all six workflows** on one query (lab section 1) and fill in the comparison table.
   *Done when* you can rank the patterns by model calls and say which one you'd ship.
2. **Routing** (lab section 2): inspect `RouteDecision` and an out-of-scope rejection.
3. **Parallel vs sequential** (lab section 3): measure latency with simulated 200 ms searches.
   *Done when* you can predict the parallel latency from the concurrency limit.
4. **Orchestrator-workers** (lab section 4): read the manager's tool calls in the run items.
5. **Implement `route_by_rules`**: a free, deterministic router (web always; github and papers by keywords).
6. **Implement `vote`**: aggregate several reviewer critiques (the voting form of parallelisation).
   *Done when* `uv run pytest modules/m03-workflow-patterns -m module` passes.

## Success criteria and autograder checks

- `route_by_rules` always includes web, adds github/papers on keywords, has no duplicates, keeps the order web, github, papers.
- `vote` returns the majority verdict (ties → `revise`), the rounded mean score, and issues ordered by how many reviewers raised them.

## Hints

- **H1:** `llm/scripted.py::route` and `schemas.Critique`.
- **H2:** `collections.Counter` for verdicts and issues; `Counter.most_common()` keeps first-seen order for equal counts.
- **H3:** `verdict = "accept" if accepts > len(c)/2 else "revise"`; `score = round(mean(scores))`; `issues = [i for i, _ in Counter(all_issues).most_common(8)]`.

## Stretch goals

- Add a `voting` workflow: three evaluator runs in parallel, aggregated with your `vote`. Is it worth 3× the review cost on the eval suite?
- Replace the LLM router with `route_by_rules` and compare pass rate and cost.

## Reflection questions

1. Parallelisation vs orchestrator-workers: who decides the subtasks in each, and what does that mean for testing?
2. When would handoffs be the right choice in a product you've worked on?

## What this teaches about production

Patterns are trade-offs you can measure. Routing saves cost only if the router is cheaper
than what it skips. Parallelism cuts latency but multiplies concurrent load on free-tier
APIs. Autonomy buys flexibility with variance. Your eval table, not a diagram, decides.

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
