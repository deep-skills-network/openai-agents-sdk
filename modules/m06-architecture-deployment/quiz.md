# M06 quiz — architecture, topology and deployment

**Q1.** A team proposes deploying each of the six agents (router, planner, three researchers, writer) as its own microservice "because it's a multi-agent system". Load is 50 requests per day. Your response?
- A. Agree: one service per agent is the standard architecture.
- B. Keep one process; agent topology doesn't dictate deployment topology. Split only when a measured need (scaling, isolation, ownership) appears.
- C. Use a service mesh to manage the six services.
- D. Merge only the three researchers.

**Q2.** On Vercel Hobby, runs that take more than 300 s end with an error page. Which change addresses the cause rather than the symptom?
- A. Raise `RA_RUN_TIMEOUT_S` to 600.
- B. Keep runs bounded under the limit (fewer searches or refinements) and, for genuinely long work, move to a job + worker topology.
- C. Stream more progress events.
- D. Retry the request automatically from the browser.

**Q3.** Users say "my run history disappears" on the Vercel demo. Run records are written to SQLite in `/tmp`. Why?
- A. SQLite corrupts under concurrency.
- B. Serverless instances have ephemeral, per-instance filesystems; records live only on the instance that wrote them, until it is recycled.
- C. Vercel blocks SQLite.
- D. The API forgets to commit transactions.

**Q4.** Which seam lets the test suite run the real agent loop with no API key?
- A. Mocking `httpx` globally.
- B. `ModelFactory`, which returns a scripted model implementing the SDK `Model` interface.
- C. Setting `OPENAI_API_KEY=test`.
- D. Disabling tracing.

**Q5.** Your public demo has an access token and per-run cost cap. A leaked token leads to 3,000 runs overnight. Which control limits total damage?
- A. The per-run cost cap.
- B. A provider-side monthly budget limit plus token rotation and a per-client rate limit in a shared store.
- C. The in-memory rate limiter.
- D. Returning 401 for unknown user agents.

**Q6.** Why does the API stream progress with Server-Sent Events instead of returning one JSON response at the end?
- A. SSE extends the platform's maximum duration.
- B. Long runs need visible progress and keep-alive through proxies; it also enables cancellation UX.
- C. JSON can't contain Markdown.
- D. FastAPI requires streaming for async endpoints.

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
