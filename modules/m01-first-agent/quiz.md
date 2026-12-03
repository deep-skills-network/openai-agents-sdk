# M01 quiz — problem framing and the agent loop

**Q1.** A client wants "AI" to route 2,000 daily support emails into 6 queues. They have 18 months of labelled routing history and the queues rarely change. What do you propose first?
- A. An agent with tools for each queue so it can reason about edge cases.
- B. A prompted LLM classifier with few-shot examples.
- C. A classical text classifier on the labelled history, with an LLM fallback only for low-confidence emails.
- D. A rules engine maintained by the support team.

**Q2.** In an Agents SDK run, the model decides to call `search_web`. Who executes the HTTP request?
- A. The model provider, on its servers.
- B. The SDK's runner, in your process, using your Python function.
- C. The model, by generating Python code that the SDK evaluates.
- D. OpenAI's hosted web search, because the tool is named `search_web`.

**Q3.** Your tool's docstring is "Search." and you have three search tools. In live mode the model keeps calling the wrong one. What is the most effective first fix?
- A. Lower the temperature.
- B. Rewrite each tool's name and description to say what it searches and when to use it.
- C. Set `tool_choice="required"`.
- D. Switch to a larger model.

**Q4.** A run takes 3 model calls without tools and 5 with one tool. A colleague asks why adding one tool added two calls. Best explanation?
- A. Tools are always called twice for reliability.
- B. Each tool round-trip needs at least one more model turn to read the tool output; if the model calls tools across several turns, each adds a turn.
- C. Tracing adds a model call per tool.
- D. The SDK validates tool arguments with an extra model call.

**Q5.** You add `SQLiteSession` to a chat agent. After 40 turns, latency and cost per turn have tripled. What is the mechanism?
- A. SQLite becomes slow beyond a few hundred rows.
- B. The session re-sends the accumulated conversation items to the model on every turn, so input tokens grow with session length.
- C. The SDK retries failed turns from the session history.
- D. Sessions disable prompt caching.

**Q6.** Why record a baseline on a few eval cases in week one, before building the multi-agent version?
- A. Graders require it.
- B. Without a baseline you can't show that added agents improved quality enough to justify their extra cost and latency.
- C. Baselines are needed to train the model.
- D. The SDK needs evaluation data to enable tracing.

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
