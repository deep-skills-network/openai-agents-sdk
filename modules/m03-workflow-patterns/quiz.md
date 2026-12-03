# M03 quiz — workflow patterns

**Q1.** Research tasks are known after planning, independent of each other, and each takes about 4 s of network time. The product needs p95 under 15 s for 6 tasks. Which pattern fits best?
- A. Prompt chaining: run the six tasks one after another.
- B. Parallelisation (sectioning) with bounded concurrency.
- C. An orchestrator agent that decides at run time which tasks to run.
- D. Handoffs between six specialist agents.

**Q2.** What is the key difference between parallelisation and orchestrator-workers?
- A. Parallelisation uses threads; orchestrator-workers uses async.
- B. In parallelisation the subtasks are fixed by code or a plan beforehand; in orchestrator-workers a model decides the subtasks dynamically.
- C. Orchestrator-workers cannot run subtasks concurrently.
- D. Parallelisation requires multiple models.

**Q3.** An LLM router adds one model call (about 300 input + 50 output tokens) to skip, on average, 1.2 unnecessary searches (each a researcher call of about 2,500 tokens). Ignoring quality, is the router worth it on cost?
- A. No. Every extra model call increases cost.
- B. Yes. It costs about 350 tokens to save about 3,000.
- C. Only if the router uses a larger model.
- D. Impossible to say without latency data.

**Q4.** You need three specialists to collaborate on one report, and the manager must combine their outputs. Agents-as-tools or handoffs?
- A. Handoffs: control should pass to each specialist in turn.
- B. Agents-as-tools: control returns to the manager after each call, so it can combine results.
- C. Either; they are identical.
- D. Neither; use separate microservices.

**Q5.** You raise `max_concurrency` from 4 to 16 to cut latency. Within an hour the share of degraded runs triples. Most likely cause?
- A. The model gets confused by parallel calls.
- B. Free-tier search APIs are rate-limiting the burst (429/403), so more sources fail.
- C. asyncio cannot handle 16 coroutines.
- D. The evaluator rejects more drafts.

**Q6.** The orchestrator workflow uses fewer searches than `parallel` on the same query. What do you conclude?
- A. The orchestrator is more efficient and should ship.
- B. Nothing yet. Fewer searches could mean missed sources; compare quality, coverage and cost on the eval suite.
- C. `parallel` has a bug.
- D. The manager model is broken.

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
