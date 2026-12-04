# M06 quiz — architecture, topology and deployment

**Q1.** A team proposes deploying each of the six agents (router, planner, three researchers, writer) as its own microservice "because it's a multi-agent system". Load is 50 requests per day. Your response?
- A. Agree: one service per agent is the standard architecture.
- B. Use a service mesh to manage the six services.
- C. Keep one process; agent topology doesn't dictate deployment topology. Split only when a measured need (scaling, isolation, ownership) appears.
- D. Merge only the three researchers.

**Q2.** On Vercel Hobby, runs that take more than 300 s end with an error page. Which change addresses the cause rather than the symptom?
- A. Keep runs bounded under the limit (fewer searches or refinements) and, for genuinely long work, move to a job + worker topology.
- B. Raise `RA_RUN_TIMEOUT_S` to 600.
- C. Stream more progress events.
- D. Retry the request automatically from the browser.

**Q3.** Users say "my run history disappears" on the Vercel demo. Run records are written to SQLite in `/tmp`. Why?
- A. SQLite corrupts under concurrency.
- B. Vercel blocks SQLite.
- C. The API forgets to commit transactions.
- D. Serverless instances have ephemeral, per-instance filesystems; records live only on the instance that wrote them, until it is recycled.

**Q4.** Which seam lets the test suite run the real agent loop with no API key?
- A. Mocking `httpx` globally.
- B. `ModelFactory`, which returns a scripted model implementing the SDK `Model` interface.
- C. Setting `OPENAI_API_KEY=test`.
- D. Disabling tracing.

**Q5.** Your public demo has an access token and per-run cost cap. A leaked token leads to 3,000 runs overnight. Which control limits total damage?
- A. A provider-side monthly budget limit plus token rotation and a per-client rate limit in a shared store.
- B. The per-run cost cap.
- C. The in-memory rate limiter.
- D. Returning 401 for unknown user agents.

**Q6.** Why does the API stream progress with Server-Sent Events instead of returning one JSON response at the end?
- A. SSE extends the platform's maximum duration.
- B. JSON can't contain Markdown.
- C. FastAPI requires streaming for async endpoints.
- D. Long runs need visible progress and keep-alive through proxies; it also enables cancellation UX.

---

## Answers

<details>
<summary><strong>Q1</strong>: show the answer</summary>

**C.** How many agents you have (agent topology) says nothing about how many services you need (deployment topology). At 50 requests a day, six services add network hops, partial failures and on-call load for no benefit. Split when a measured need appears. **A** and **B** follow fashion; **D** is still an unmeasured split.

</details>

<details>
<summary><strong>Q2</strong>: show the answer</summary>

**A.** 300 s is a hard platform limit, so the run must fit under it, or long work must move off the request path to a job queue and a worker. **B** sets the app's deadline above the platform's, so the platform kills runs first and nothing gets logged. **C** doesn't extend the limit. **D** hits the same limit again and multiplies cost.

</details>

<details>
<summary><strong>Q3</strong>: show the answer</summary>

**D.** Each serverless instance has its own temporary `/tmp`. A record written on one instance is invisible to the others and disappears when that instance is recycled. Durable state needs an external store. **A**, **B** and **C** aren't the cause.

</details>

<details>
<summary><strong>Q4</strong>: show the answer</summary>

**B.** Agents get their model from `ModelFactory`. In scripted mode it returns `ScriptedModel`, which implements the SDK's `Model` interface, so the real `Runner`, tools, guardrails and parsing all run with no key. **A** mocks at the wrong layer and is brittle, **C** still calls the real API and fails, and **D** is unrelated.

</details>

<details>
<summary><strong>Q5</strong>: show the answer</summary>

**A.** A per-run cap limits each run, not how many runs happen. Total damage is bounded by a provider-side budget limit, rotating the leaked token, and a rate limit that every instance shares. **C** doesn't work across serverless instances; **D** is trivially spoofed.

</details>

<details>
<summary><strong>Q6</strong>: show the answer</summary>

**D.** Runs take tens of seconds. Streaming shows progress, keeps the connection alive through proxies and lets the user cancel. It does not extend the platform's duration limit (**A**). **B** and **C** are false.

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
