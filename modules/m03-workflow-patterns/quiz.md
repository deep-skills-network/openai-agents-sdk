# M03 quiz — workflow patterns

Single best answer. Commit to an answer for every question before you open the answers at the end: retrieval is what makes it stick.

**Q1.** Research tasks are known after planning, independent of each other, and each takes about 4 s of network time. The product needs p95 under 15 s for 6 tasks. Which pattern fits best?
- A. Prompt chaining, with a budget check between tasks so a slow task can't overrun.
- B. An orchestrator agent that decides at run time which of the six tasks to run.
- C. Parallelisation (sectioning) with bounded concurrency and a deadline per task.
- D. Handoffs between six specialist agents, one per task.

**Q2.** What is the key difference between parallelisation and orchestrator-workers?
- A. In parallelisation the subtasks are fixed by code or a plan beforehand; in orchestrator-workers a model decides them at run time.
- B. Parallelisation runs subtasks concurrently; orchestrator-workers always runs them one at a time.
- C. Parallelisation needs separate models per subtask; orchestrator-workers uses one model throughout.
- D. Orchestrator-workers uses handoffs between workers; parallelisation uses agents as tools.

**Q3.** An LLM router adds one model call (about 300 input + 50 output tokens) and skips, on average, 1.2 unnecessary searches, each a researcher costing about 2,500 tokens. Ignoring quality, is the router worth it on cost?
- A. No: any extra model call raises cost per request, so routing never saves money.
- B. Only if the router runs on a larger model, so it skips more searches reliably.
- C. Not without latency data, since the router adds a sequential step.
- D. Yes: it spends about 350 tokens to save about 3,000, though a rules router would save the 350 too.

**Q4.** You need three specialists to contribute to one report, and the final report must combine and reconcile their outputs. Agents as tools or handoffs?
- A. Handoffs, chained so each specialist adds a section before passing control to the next.
- B. Agents as tools: control returns to a coordinator after each call, so it can combine the results.
- C. Handoffs, with the final specialist instructed to merge everything it received.
- D. Either works equally well; the SDK treats both as tool calls.

**Q5.** You raise `max_concurrency` from 4 to 16 to cut latency. Within an hour, the share of degraded runs triples. Most likely cause?
- A. The search providers' free tiers are rate-limiting the bursts (429/403), so more sources fail.
- B. The model loses track of context when more tool outputs arrive at once.
- C. asyncio's event loop starts dropping tasks above about ten concurrent coroutines.
- D. The evaluator rejects more drafts because parallel research returns findings out of order.

**Q6.** `chain` and `parallel` make the same number of model calls on the same query. What does switching from `chain` to `parallel` change?
- A. Cost and latency both fall, because concurrent calls share a context.
- B. Cost falls, because the provider bills concurrent requests at a discount.
- C. Latency falls; cost stays the same, and peak load on your providers rises.
- D. Nothing measurable until you also add a router.

**Q7.** Three reviewers, each the same model with the same prompt, vote on whether a draft ships. Why may the majority be less reliable than the independent-voter maths suggests?
- A. Majority voting needs an odd number of voters above five to be stable.
- B. Concurrent calls to the same model are routed to a cheaper variant.
- C. The SDK caches the first reviewer's answer and returns it to the other two.
- D. Their errors are correlated: the same model and prompt tend to fail on the same drafts.

**Q8.** A triage agent hands off a message that contains both a billing problem and an API outage. Customers report getting only half an answer. What is the root cause?
- A. A handoff transfers the conversation to one specialist, who owns the reply; nothing returns to combine answers.
- B. The triage model exceeded `max_turns` while deciding between the two desks.
- C. The specialists' `handoff_description` fields are too short for the model to read.
- D. Handoffs drop the user's message and pass only a summary to the specialist.

---

## Answers

<details>
<summary><strong>Q1</strong>: show the answer</summary>

**C.** Known, independent subtasks are sectioning's sweet spot. Sequentially, 6 × 4 s = 24 s, which blows the budget whatever **A**'s checks do. With 4 in flight it's 2 waves, about 8 s plus planning and writing. **B** adds model-driven variance and calls for no benefit, since the tasks are already known. **D** gives control to one agent at a time and nothing comes back to combine the results.

</details>

<details>
<summary><strong>Q2</strong>: show the answer</summary>

**A.** The difference is *who decides the subtasks*. **B** is wrong: a manager can request several workers in one turn, and the SDK runs them concurrently. **C** is false: both can use one model. **D** inverts the SDK terms: orchestrator-workers is built with agents as tools.

</details>

<details>
<summary><strong>Q3</strong>: show the answer</summary>

**D.** About 350 tokens spent against 1.2 × 2,500 = 3,000 saved. And a rules router makes the same source decision for nothing, which is why you try rules first. **A** ignores what the call saves. **B** raises the cost of the router without changing the arithmetic. **C** is a fair concern for some products, but the question asked about cost.

</details>

<details>
<summary><strong>Q4</strong>: show the answer</summary>

**B.** Someone must see every result to combine and reconcile them, so control has to come back: agents as tools. **A** and **C** make the last specialist a coordinator it wasn't designed to be, and earlier outputs reach it only as conversation history. **D** is false: a handoff transfers control; a tool call returns it.

</details>

<details>
<summary><strong>Q5</strong>: show the answer</summary>

**A.** Concurrency is load. Free tiers rate-limit bursts, so more searches fail, and those runs come back `degraded`. **B** and **D** describe mechanisms that don't exist in this design (each researcher sees only its own task). **C** is false: asyncio handles thousands of coroutines.

</details>

<details>
<summary><strong>Q6</strong>: show the answer</summary>

**C.** The same calls happen, just overlapped in time, so wall time drops while total tokens don't, and more requests hit your providers at once. **A** and **B** are false: concurrent requests don't share context, and they're billed the same. **D** confuses two independent choices.

</details>

<details>
<summary><strong>Q7</strong>: show the answer</summary>

**D.** The independent-voter maths (for example 0.8 per voter → 0.896 for a 2-of-3 majority) assumes uncorrelated errors. Identical voters fail on the same hard drafts, so the majority repeats the mistake. Diversity (different prompts, rubrics or models) and measurement against human labels are what make voting pay. **A**, **B** and **C** are false.

</details>

<details>
<summary><strong>Q8</strong>: show the answer</summary>

**A.** A handoff transfers ownership to one desk, so the part of the request that desk doesn't handle is silently dropped. Fix it with onward handoffs between desks, or with a coordinator that calls both desks as tools. **B** would raise an error, not give half an answer. **C** affects which desk is chosen, not the half-answer. **D** is false: the specialist receives the conversation.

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
