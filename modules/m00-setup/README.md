# M00 · Setup, repo tour, Pydantic and asyncio for agents

`L00.1 · Guided build · 1.5–2 h · Difficulty: easy · Best run: live (≈ ₹1) · Local fallback: yes (default)`

## Why this matters in production

Agent systems are mostly I/O: model calls, API calls, page fetches. Two Python skills decide
whether that I/O is safe and fast: **Pydantic** (typed contracts that fail loudly at the
boundary instead of corrupting the next stage) and **asyncio** (doing independent I/O
concurrently, with limits and deadlines). Teams that skip these end up with agents that are
slow, flaky and impossible to test.

## Learning objectives

1. Install the project reproducibly with `uv` and run it against a live model (and, for tests, a deterministic test double).
2. Explain what an LLM "sees" when you give it a Pydantic `output_type` (the JSON schema).
3. Run independent I/O concurrently with `asyncio.gather`, bounded by a semaphore, with per-task timeouts and partial-failure handling.

## Prerequisites and setup

- Python experience; no prior AI experience needed.
- Install [uv](https://docs.astral.sh/uv/getting-started/installation/), then from the repo root:

```bash
uv sync --all-groups
uv run research-assistant workflows
uv run jupyter lab modules/m00-setup/lab.ipynb
```

Then copy `.env.example` to `.env` and set `RA_MODEL_PROVIDER=openai` with your `OPENAI_API_KEY` (or `ollama` for a local model). Sections 1–3 need no key at all; without one, section 4 runs in scripted mode.

## How to run this lab

This course is designed to be run against a real model. Set `RA_MODEL_PROVIDER=openai` (or `ollama`) as described in [docs/testing-modes.md](../../docs/testing-modes.md). Every lab also runs in **scripted mode** (a deterministic test double, no key needed), which shows the mechanics but is not evidence of model behaviour.

| Lab section | Best mode | Why |
|---|---|---|
| 1–3 Environment, Pydantic, asyncio | any | Pure Python; no model involved |
| 4 First research run | **live** | See a real model plan, search and write; compare with scripted later |

## Starter state

Fresh clone. `exercise_m00.py` contains two functions/classes marked `NotImplementedError`.

## Tasks

1. **Run the app.** `uv run research-assistant ask "Compare agent frameworks for production" --metrics`.
   *Done when* you get a brief with citations and a metrics block showing your model (`gpt-6-luna`, your Ollama model, or `scripted` if you have no key yet).
2. **Work through `lab.ipynb`** (Pydantic, then asyncio). Answer each 🔮 prediction before running the cell.
   *Done when* every cell has run and you wrote down your predictions.
3. **Implement `SearchHit`** in `exercise_m00.py`: https-only URL, stripped non-empty title, score in [0, 1].
   *Done when* `uv run pytest modules/m00-setup -m module -k hit` passes.
4. **Implement `fetch_all`**: run fetchers concurrently (max `max_concurrency` at a time), each with a timeout; return results in input order plus a list of error descriptions.
   *Done when* `uv run pytest modules/m00-setup -m module` passes.

## Success criteria and autograder checks

`check_m00.py` verifies:
- invalid URLs, blank titles and out-of-range scores are rejected; titles are stripped
- `fetch_all` never runs more than `max_concurrency` fetchers at once
- results preserve input order; failed or timed-out fetchers yield `None` plus an error entry
- total time shows real concurrency (much less than the sum of all delays)

## Hints

- **H1 (where to look):** `src/research_assistant/schemas.py` for validators; `workflows/base.py::research_parallel` for the concurrency shape.
- **H2 (mechanism):** `field_validator` for single fields. `asyncio.Semaphore` + `asyncio.timeout()` inside a wrapper coroutine, then `asyncio.gather(..., return_exceptions=True)`.
- **H3 (near-solution):** wrap each fetcher: `async with sem: async with asyncio.timeout(t): return await f()`. Zip the gathered results with indexes; exceptions become `None` plus `f"{i}: {type(e).__name__}"`.

## Stretch goals

- Add jittered exponential backoff for a fetcher that fails with a retryable error (compare with `tools/http.py`).
- Measure what happens to total time as you vary `max_concurrency` from 1 to 8.

## Reflection questions

1. Why does `asyncio.gather` without `return_exceptions=True` make one slow source a single point of failure?
2. A model returns JSON that passes `json.loads` but fails your Pydantic model. Where should that failure surface, and why there?

## What this teaches about production

Concurrency without limits becomes a self-inflicted DDoS on free-tier APIs; concurrency
without timeouts becomes a hung request; and untyped hand-offs between agents become silent
data corruption. Every later module relies on these three habits.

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
