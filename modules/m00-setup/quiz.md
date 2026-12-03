# M00 quiz — Pydantic, asyncio and reproducible setup

Single best answer. Answer keys are provided to enrolled learners.

**Q1.** Your planner agent has `output_type=ResearchPlan`. The model replies with well-formed JSON in which `tasks` is an empty list. With `tasks: list[SearchTask] = Field(min_length=1)`, what happens?
- A. The run continues; the researcher stage receives zero tasks and the writer produces an empty report.
- B. Parsing fails at the planner boundary with a validation error the workflow can handle or report.
- C. The SDK silently retries the model call until it returns a non-empty list.
- D. Pydantic fills `tasks` with a default task so downstream code never sees an empty list.

**Q2.** You fan out 12 searches with `asyncio.gather` and no other changes. A teammate reports intermittent HTTP 429 errors from the free-tier search API. What is the most direct fix?
- A. Switch to threads with `ThreadPoolExecutor` so the calls are "really" parallel.
- B. Add `return_exceptions=True` so the 429s don't crash the run.
- C. Bound in-flight calls with an `asyncio.Semaphore` and retry 429s with backoff.
- D. Call the searches sequentially to be safe.

**Q3.** One of four parallel searches hangs indefinitely. You use `asyncio.gather(..., return_exceptions=True)` but no timeouts. What does the user experience?
- A. Three results arrive quickly and the hung one is reported as an exception.
- B. The request hangs until a platform limit kills it, and no results are returned.
- C. `return_exceptions=True` cancels the hung task after the others finish.
- D. The event loop detects the hang and raises `TimeoutError` automatically.

**Q4.** A learner's notebook works on their laptop but CI fails with a different `openai-agents` behaviour. The repo has a `pyproject.toml` with `openai-agents>=0.20` and no lockfile committed. What should change first?
- A. Pin every dependency to `==` in `pyproject.toml` by hand.
- B. Commit `uv.lock` and make CI install with `uv sync --locked`.
- C. Add a retry around the failing CI step.
- D. Ask learners to use the same operating system as CI.

**Q5.** Why does `Settings` reject `RA_MODEL_PROVIDER=openai` without `OPENAI_API_KEY` at start-up instead of when the first model call happens?
- A. Pydantic cannot validate secrets lazily.
- B. Failing at start-up turns a mid-run failure (after spending on other calls) into an immediate, obvious configuration error.
- C. The OpenAI SDK requires the key at import time.
- D. It prevents the key from appearing in logs.

**Q6.** In `fetch_all`, a learner collects errors with `except Exception` inside each wrapper and also passes `return_exceptions=True`. Which failure would still escape and cancel the whole batch?
- A. A `TimeoutError` from `asyncio.timeout`.
- B. A `RuntimeError` raised by a fetcher.
- C. `asyncio.CancelledError` when the caller itself is cancelled.
- D. An HTTP 500 wrapped in a `ToolError`.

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
