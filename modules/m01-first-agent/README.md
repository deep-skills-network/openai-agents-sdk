# M01 · From business problem to first agent

`L01.1 · Guided build · 2–3 h · Difficulty: easy · Best run: live (≈ ₹3) · Local model: Ollama · No key: scripted mode`

## Why this matters in production

The most expensive agent is the one that should never have been built. Teams routinely put
an LLM where a rule or a classifier would do, then pay for it in cost, latency and
unpredictability. Engineers who can frame the problem first, and then build the *smallest*
agent that meets the need, are the ones clients trust.

## Learning objectives

1. Place a business request on the **solution ladder** (rules → classical ML → single LLM call → workflow → agent) and justify it.
2. Explain the **agent loop**: model call → tool call → tool result → model call → final output.
3. Write a function tool whose name, docstring and schema guide the model, and inspect what the SDK sends.
4. Record a **baseline** on five eval cases before improving anything.

## Prerequisites and setup

M00 complete, with live mode configured in `.env` (see the table below).

## How to run this lab

This course is designed to be run against a real model. Set `RA_MODEL_PROVIDER=openai` (or `ollama`) as described in [docs/testing-modes.md](../../docs/testing-modes.md). Every lab also runs in **scripted mode** (a deterministic test double, no key needed), which shows the mechanics but is not evidence of model behaviour.

| Lab section | Best mode | Why |
|---|---|---|
| 1 Problem framing | any | No model calls |
| 2–3 Agent loop, tools are prompts | **live** | Tool choice and turn count are model behaviour |
| 4 Tracing and sessions | **live** | Real spans carry token usage; session growth costs real tokens |
| 5 Baseline | **live** | A baseline only means something against a real model |

## Starter state

`exercise_m01.py`: `choose_solution`, `needs_human_approval`, `reading_time_minutes`, `estimate_reading_time` are stubs.

## Tasks

1. **Frame the problem.** Read `docs/architecture.md` (problem statement and requirements). In the lab, classify four client requests on the ladder.
   *Done when* you can defend each placement in two sentences.
2. **Run the agent loop by hand** (lab section 2) and list the items the run produced.
   *Done when* you can point to the tool call, the tool output and the final message.
3. **Implement the solution ladder** (`choose_solution`, `needs_human_approval`).
   *Done when* `uv run pytest modules/m01-first-agent -m module -k ladder` passes.
4. **Write a function tool** `estimate_reading_time` around `reading_time_minutes`.
   *Done when* all M01 checks pass and the tool schema shows a required `text` parameter.
5. **Record a baseline** for the `single` workflow on five dev cases (lab section 5).
   *Done when* you have a pass rate written in your notes. You'll beat it later.

## Success criteria and autograder checks

- `choose_solution` returns the cheapest adequate rung for each profile.
- `needs_human_approval` is true only for external side effects with high error cost.
- `reading_time_minutes` rounds up, returns at least 1, rejects non-positive speeds.
- `estimate_reading_time` is a `FunctionTool` named `estimate_reading_time`, `text` is required,
  `words_per_minute` is optional, and the description explains what it returns.

## Hints

- **H1:** The ladder order is in this README's first objective. Tools: `tools/function_tools.py`.
- **H2:** Check rungs from cheapest to most expensive and return at the first one that fits. `@function_tool` builds the schema from type hints and the docstring's `Args:` section.
- **H3:** `if p.rules_suffice: return "rules"`, then `if not p.needs_language_understanding: return "classical_ml"`, and so on. For the tool: `@function_tool` on a function taking `text: str, words_per_minute: int = 230` that calls `reading_time_minutes`.

## Stretch goals

- Run the lab once with `RA_MODEL_PROVIDER=ollama` and compare tool-calling reliability.
- Add a second tool and watch how the tool description changes which tool the model picks (live mode).

## Reflection questions

1. Which of your four classified requests would you push back on with a client, and how would you phrase it?
2. Why measure a baseline *before* building the multi-agent version?

## What this teaches about production

An agent is a loop with a budget, not magic. Every model turn costs money and latency and
can go wrong. Knowing exactly which turns your design needs, and why, is what lets you
estimate cost, set limits and debug traces later.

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
