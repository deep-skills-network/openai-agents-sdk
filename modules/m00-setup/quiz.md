# M00 quiz — Pydantic, asyncio and reproducible setup

Single best answer. Commit to an answer for every question before you open the answers at the end: retrieval is what makes it stick.

**Q1.** Your planner agent has `output_type=ResearchPlan`. The model replies with well-formed JSON in which `tasks` is an empty list. With `tasks: list[SearchTask] = Field(min_length=1)`, what happens?
- A. The run continues; the researcher stage receives zero tasks and the writer produces an empty report.
- B. The SDK silently retries the model call until it returns a non-empty list.
- C. Pydantic fills `tasks` with a default task so downstream code never sees an empty list.
- D. Parsing fails at the planner boundary with a validation error the workflow can handle or report.

**Q2.** You fan out 12 searches with `asyncio.gather` and no other changes. A teammate reports intermittent HTTP 429 errors from the free-tier search API. What is the most direct fix?
- A. Switch to threads with `ThreadPoolExecutor` so the calls are "really" parallel.
- B. Add `return_exceptions=True` so the 429s don't crash the run.
- C. Bound in-flight calls with an `asyncio.Semaphore` and retry 429s with backoff.
- D. Call the searches sequentially to be safe.

**Q3.** One of four parallel searches hangs indefinitely. You use `asyncio.gather(..., return_exceptions=True)` but no timeouts. What does the user experience?
- A. The request hangs until a platform limit kills it, and no results are returned.
- B. Three results arrive quickly and the hung one is reported as an exception.
- C. `return_exceptions=True` cancels the hung task after the others finish.
- D. The event loop detects the hang and raises `TimeoutError` automatically.

**Q4.** A learner's notebook works on their laptop but CI fails with a different `openai-agents` behaviour. The repo has a `pyproject.toml` with `openai-agents>=0.20` and no lockfile committed. What should change first?
- A. Pin every dependency to `==` in `pyproject.toml` by hand.
- B. Commit `uv.lock` and make CI install with `uv sync --locked`.
- C. Add a retry around the failing CI step.
- D. Ask learners to use the same operating system as CI.

**Q5.** Why does `Settings` reject `RA_MODEL_PROVIDER=openai` without `OPENAI_API_KEY` at start-up instead of when the first model call happens?
- A. Pydantic cannot validate secrets lazily.
- B. The OpenAI SDK requires the key at import time.
- C. It prevents the key from appearing in logs.
- D. Failing at start-up turns a mid-run failure (after spending on other calls) into an immediate, obvious configuration error.

**Q6.** In `fetch_all`, a learner collects errors with `except Exception` inside each wrapper and also passes `return_exceptions=True`. Which failure would still escape and cancel the whole batch?
- A. `asyncio.CancelledError` when the caller itself is cancelled.
- B. A `TimeoutError` from `asyncio.timeout`.
- C. A `RuntimeError` raised by a fetcher.
- D. An HTTP 500 wrapped in a `ToolError`.

---

## Answers

<details>
<summary><strong>Q1</strong>: show the answer</summary>

**D.** `min_length=1` makes an empty list invalid, so validation fails at the planner's boundary and the SDK raises `ModelBehaviorError`, which your workflow can catch and report. **A** is what happens *without* the constraint: the empty plan flows on silently. **B** is a common belief, but the SDK does not retry invalid output for you; retrying is your decision. **C**: Pydantic never invents a value for a required field.

</details>

<details>
<summary><strong>Q2</strong>: show the answer</summary>

**C.** The 429s mean too many requests are in flight. A semaphore caps concurrency where the requests start, and backoff handles the occasional limit. **A** changes *how* calls run, not how many hit the API at once. **B** hides the errors but still loses those results. **D** works but throws away the latency gain you wanted.

</details>

<details>
<summary><strong>Q3</strong>: show the answer</summary>

**A.** `return_exceptions=True` only turns *raised* exceptions into values; it never cancels anything. A hung awaitable keeps `gather` waiting, so the whole request hangs until something outside kills it. Only an explicit deadline (`asyncio.timeout`) bounds it. **B** and **D** describe behaviour asyncio doesn't have; **C** confuses exception handling with cancellation.

</details>

<details>
<summary><strong>Q4</strong>: show the answer</summary>

**B.** A lockfile pins the whole resolved dependency tree, including transitive packages such as `openai`, and `uv sync --locked` makes CI fail when the lock is stale instead of quietly resolving something new. **A** pins direct dependencies only and soon becomes unmaintainable. **C** and **D** treat the symptom.

</details>

<details>
<summary><strong>Q5</strong>: show the answer</summary>

**D.** Fail fast: a configuration error should surface before any money is spent, not after the planner and three researchers have already run. **A** and **B** are not true. **C** is a real concern, but `SecretStr` handles it, not start-up validation.

</details>

<details>
<summary><strong>Q6</strong>: show the answer</summary>

**A.** `asyncio.CancelledError` derives from `BaseException`, not `Exception`, so `except Exception` doesn't catch it. That's correct: cancellation means the caller has given up, so it must propagate. **B**, **C** and **D** are `Exception` subclasses, so the wrapper turns them into error entries.

</details>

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
