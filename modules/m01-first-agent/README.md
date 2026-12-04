# M01 · From business problem to first agent

`L01.1 · Guided build · 3–4 h · Difficulty: easy · Best run: live (≈ ₹3) · Local model: Ollama · No key: scripted mode`

## Why this matters in production

The most expensive agent is the one that should never have been built. Teams routinely put
an LLM where a rule or a classifier would do, then pay for it in cost, latency and
unpredictability. Engineers who can frame the problem first, and then build the *smallest*
agent that meets the need, are the ones clients trust. And once you do build one, you need
an exact mental model of the loop: who executes what, what each turn costs, and how it fails.

## Learning objectives

1. Place a business request on the **solution ladder** (rules → classical ML → single LLM call → workflow → agent) and justify it.
2. Explain a model call as a **stateless function** and what that means for cost, memory and nondeterminism.
3. Trace the **agent loop**: model call → tool call request → your code runs the tool → model call → final output.
4. Build an agent with the SDK's building blocks (`Agent`, `Runner`, `@function_tool`, `output_type`, run context) and write tools the model chooses correctly.
5. Handle a runaway loop with **`max_turns`** and explain what has already been paid for.
6. Record a **baseline** on five eval cases before improving anything.

## Where the theory is

The lab is the textbook for this module. Read its *Concepts* sections before the code:
section 1 (the ladder), section 2 (model calls, tool calling, the agent loop, the SDK's
building blocks, how runs fail), and the short concept notes in sections 4–6. Every 🔮
prediction has a collapsed answer, and section 8 ends with recall questions.

## Prerequisites and setup

M00 complete, with live mode configured in `.env` (see the table below).

## How to run this lab

Open `lab.ipynb` in VS Code (select the `.venv` kernel) or JupyterLab (`uv run jupyter lab`); [docs/getting-started.md](../../docs/getting-started.md#5-open-a-lab-in-vs-code-or-jupyterlab) has the steps. The course is designed to be run against a real model: set `RA_MODEL_PROVIDER=openai` (or `ollama`) in the `.env` at the repo root. Every lab also runs in **scripted mode** (a deterministic test double, no key needed), which shows the mechanics but is not evidence of model behaviour. The lab's first cell prints which `.env` it loaded and which mode you're in.

| Lab section | Best mode | Why |
|---|---|---|
| 1–2 Ladder and concepts | any | No model calls |
| 3–5 First agent, tools, `max_turns` | **live** | Tool choice and turn count are model behaviour |
| 6 Tracing and sessions | **live** | Real spans carry token usage; session growth costs real tokens |
| 7 Baseline | **live** | A baseline only means something against a real model |

## Commands for this module

Run these from the repo root, in a terminal (VS Code: *Terminal → New Terminal*). `uv run` runs each command inside the project's environment; [docs/getting-started.md](../../docs/getting-started.md) explains the setup.

**Run the agent you'll build, from the terminal.** The `single` workflow is one agent with search
tools, the same shape as lab section 3. `--metrics` shows how many model calls (`requests`) and
tool calls (`tool_calls`) the run took.

```bash
uv run research-assistant ask "Compare open-source agent frameworks for enterprise use" --workflow single --metrics
```

**You should see** two `·` progress lines, the brief, then the metrics. In scripted mode expect
`"requests": 2` and `"tool_calls": 2`: one turn to ask for both searches, one to write. A live
model may take more turns; compare its numbers with the lab's explanation of the agent loop.

**Check your exercise.** Runs this module's autograder: `-m module` selects the checks, and `-k` narrows them to the ones whose names contain a word. In VS Code you can run the same checks from the **Testing** panel.

```bash
uv run pytest modules/m01-first-agent -m module
uv run pytest modules/m01-first-agent -m module -k "ladder"
uv run pytest modules/m01-first-agent -m module -k "reading or schema"
uv run pytest modules/m01-first-agent -m module -k "configuration"
uv run pytest modules/m01-first-agent -m module -k "ask_"
```

The `-k` lines check one part at a time: `ladder` for Part A; `reading or schema` for Part B; `configuration` for Part C; `ask_` for Part D.

**You should see** `skipped` for parts you haven't started, `passed` for parts that meet every rule, and for a failure a message naming the rule you missed.

## Starter state

`exercise_m01.py` has four parts, all stubs: A `choose_solution` and `needs_human_approval`;
B `reading_time_minutes` and the `estimate_reading_time` tool; C `build_research_agent`;
D `ask`. Parts C and D use the SDK; the autograder runs them against the scripted test
double, so they need no key.

## Tasks

1. **Frame the problem.** Read `docs/architecture.md` (problem statement and requirements). In the lab, classify four client requests on the ladder.
   *Done when* you can defend each placement in two sentences.
2. **Run the agent loop by hand** (lab sections 2–3) and list the items the run produced.
   *Done when* you can point to the tool call request, the tool output and the final message, and say who executed the tool.
3. **Part A: the solution ladder** (`choose_solution`, `needs_human_approval`).
   *Done when* `uv run pytest modules/m01-first-agent -m module -k ladder` passes.
4. **Part B: a function tool** `estimate_reading_time` around `reading_time_minutes`.
   *Done when* `-k "reading or schema"` passes and the schema shows a required `text` parameter.
5. **Part C: your first agent.** `build_research_agent(model)` returns the agent from lab section 3.
   *Done when* `-k configuration` passes.
6. **Part D: run it safely.** `ask(...)` runs the agent, reports model calls and tool calls, and turns `MaxTurnsExceeded` into a clear "stopped early" answer.
   *Done when* all M01 checks pass.
7. **Record a baseline** for the `single` workflow on five dev cases (lab section 7).
   *Done when* you have a pass rate, and the mode you ran in, written in your notes.

## Success criteria and autograder checks

- `choose_solution` returns the cheapest adequate rung for each profile.
- `needs_human_approval` is true only for external side effects with high error cost.
- `reading_time_minutes` rounds up, returns at least 1, rejects non-positive speeds.
- `estimate_reading_time` is a `FunctionTool` named `estimate_reading_time`, `text` is required,
  and the description explains what it returns.
- `build_research_agent` uses the model it is given, both search tools, `prompts.ASSISTANT` and `output_type=Report`.
- `ask` returns the report, 2 model calls and `["search_web", "search_github"]` for the
  scripted run; with `max_turns=1` it returns `stopped_early=True`, no report, and 1 model call paid for.

Every check prints which rule you missed when it fails.

## Hints

- **H1 (where to look):** the ladder order is in objective 1. Tools: `tools/function_tools.py`. The agent: lab section 3. `MaxTurnsExceeded` and `run_data`: lab section 5.
- **H2 (mechanism):** check rungs from cheapest to most expensive and return at the first that fits. `@function_tool` builds the schema from type hints and the docstring's `Args:` section. In `ask`, wrap `Runner.run` in `try/except MaxTurnsExceeded`; tool names come from items whose `type == "tool_call_item"`.
- **H3 (near-solution):** `if p.rules_suffice: return "rules"`, then `if not p.needs_language_understanding: return "classical_ml"`, and so on. For `ask`: `result = await Runner.run(agent, question, context=context, max_turns=max_turns)`; on the exception, `exc.run_data.context_wrapper.usage.requests`.

## Stretch goals

- Run the lab once with `RA_MODEL_PROVIDER=ollama` and compare tool-calling reliability with the OpenAI model.
- Add your `estimate_reading_time` tool to the agent and ask "how long would this brief take to read?". Does the model call it? Rewrite the docstring until it reliably does (live mode).
- Add the `evidence_so_far` tool from lab section 4 and confirm in its schema that the run context is invisible to the model.

## Reflection questions

1. Which of your four classified requests would you push back on with a client, and how would you phrase it?
2. Why measure a baseline *before* building the multi-agent version?
3. Your agent hits `max_turns` on 3% of live runs. What would you look at first in the traces, and what would you change?

## What this teaches about production

An agent is a loop with a budget, not magic. Every model turn costs money and latency and
can go wrong, often silently. Knowing exactly which turns your design needs, who executes
what, and what's already been paid for when something stops, is what lets you estimate
cost, set limits and debug traces later.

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
