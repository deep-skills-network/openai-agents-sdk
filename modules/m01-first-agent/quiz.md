# M01 quiz — problem framing and the agent loop

Single best answer. Commit to an answer for every question before you open the answers at the end: retrieval is what makes it stick.

**Q1.** A client wants "AI" to route 2,000 daily support emails into 6 queues. They have 18 months of labelled routing history, and the queues rarely change. What do you propose first?
- A. A prompted LLM classifier with few-shot examples drawn from the labelled history.
- B. An agent with a tool per queue, so it can reason about ambiguous emails.
- C. A classical text classifier trained on the history, with an LLM only for low-confidence emails.
- D. A rules engine of keyword lists maintained by the support team.

**Q2.** In an Agents SDK run, the model decides to call your `search_web` function tool. Where does the HTTP request to the search API run?
- A. In your process: the SDK calls your Python function and sends its return value back to the model.
- B. On the model provider's servers, which call the URL described in the tool schema.
- C. In a sandbox where the SDK executes Python code the model generated for the call.
- D. In OpenAI's hosted web search, because the SDK maps tools named `search_web` to it.

**Q3.** Your agent has three search tools whose docstrings are all "Search.". In live mode it keeps calling the wrong one. What is the most effective first fix?
- A. Lower the temperature so the model makes the same choice every time.
- B. Set `tool_choice="required"` so the model must call a tool on the first turn.
- C. Move to a larger model, which is better at inferring intent from tool names.
- D. Rewrite each tool's name and description to say what it searches, when to use it and what it returns.

**Q4.** A run makes 2 model calls when the model answers directly, and 4 when it uses tools. Why can tool use add more than one call?
- A. The SDK validates each tool's arguments with an extra model call before running it.
- B. Each tool round trip needs another model call to read the outputs, and a model may request tools across several turns.
- C. Tracing records each tool call as its own model response, and those are billed.
- D. The SDK calls the model again after each tool to check that the output is safe.

**Q5.** A teammate sets `max_turns=3` "to cap cost at three model calls". A run hits the limit. What has happened?
- A. Three model calls and the tools they requested were paid for, and the run raised `MaxTurnsExceeded` with no final output.
- B. The SDK cancelled the tool calls from the last turn, so only the model calls were paid for.
- C. The SDK returned the last partial answer as `final_output` and logged a warning.
- D. The SDK made one extra call asking the model to summarise, then stopped.

**Q6.** You add `SQLiteSession` to a chat agent. After 40 turns, latency and cost per turn have roughly tripled. What is the mechanism?
- A. SQLite lookups slow down once the session table holds a few thousand rows.
- B. The SDK replays failed turns from the session history to keep the conversation consistent.
- C. The session re-sends the accumulated conversation items as input on every turn, so input tokens keep growing.
- D. Sessions disable prompt caching, so every turn is billed at the full input rate.

**Q7.** A tool needs to know which user is asking, so it can check that user's quota. Where should the user id come from?
- A. A required `user_id` tool parameter, described clearly so the model always passes it.
- B. The system prompt: "The current user is u-123. Pass this id to every tool."
- C. The first line of the user's message, parsed by the tool.
- D. The run context passed to `Runner.run`, read through `RunContextWrapper` and set by trusted code.

**Q8.** Why record a baseline on a few eval cases in week one, before building the multi-agent version?
- A. The SDK needs evaluation results before it can enable tracing.
- B. Without it you can't show that extra agents improved quality enough to justify their cost and latency.
- C. It gives the model examples to learn from in later runs.
- D. It proves the single agent is good enough to ship.

---

## Answers

<details>
<summary><strong>Q1</strong>: show the answer</summary>

**C.** Labelled history plus a fixed, stable label set is the textbook case for classical ML: cheap per email, fast, and measurable with precision and recall. An LLM earns its cost only on the low-confidence tail. **A** works, but costs a model call per email forever and throws away 18 months of labels. **B** is autonomy for a single classification decision. **D** fails on free text and becomes a maintenance burden.

</details>

<details>
<summary><strong>Q2</strong>: show the answer</summary>

**A.** A function tool is your code. The model only *requests* the call (name plus JSON arguments); the SDK runs your function in your process and sends the result back as the next input. **B** and **C** are common mental models, and both are wrong. **D** confuses function tools with OpenAI's *hosted* tools (such as `WebSearchTool`), which you add explicitly and which do run on OpenAI's side.

</details>

<details>
<summary><strong>Q3</strong>: show the answer</summary>

**D.** Tool names and descriptions are the model's only basis for choosing between tools: they are prompts. **A** makes the wrong choice more consistent. **B** forces *a* call, not the right one. **C** might help a little, at a higher price for every call, and still leaves the model guessing.

</details>

<details>
<summary><strong>Q4</strong>: show the answer</summary>

**B.** The model is stateless and never executes tools, so after any tool round trip it must be called again to read the outputs. If it searches, reads, then searches again, each round adds a call. **A** and **D** describe checks the SDK doesn't make with the model. **C** confuses tracing (which records) with billing (which counts model calls).

</details>

<details>
<summary><strong>Q5</strong>: show the answer</summary>

**A.** The tools requested in the last allowed turn still run before the limit is checked, and then the run raises `MaxTurnsExceeded` with no output: you paid for the work and got nothing. `max_turns` is a safety cap, not a budget; bound cost in code. **B**, **C** and **D** describe behaviour the SDK doesn't have (lab section 5 shows what actually happens).

</details>

<details>
<summary><strong>Q6</strong>: show the answer</summary>

**C.** The model is stateless, so a session works by re-sending the stored items on every turn. Input tokens grow with the conversation, and so do cost and latency. Fixes: trim, summarise, or keep bulky data out of the conversation. **A** is not the bottleneck at this scale, **B** doesn't happen, and **D** is false: a stable prefix of earlier turns is actually what prompt caching rewards.

</details>

<details>
<summary><strong>Q7</strong>: show the answer</summary>

**D.** Identity must come from trusted code, through the run context, which the model never sees and can't change. **A**, **B** and **C** all let the model, or text that steers it (a prompt injection in a web page, say), choose whose quota is used: a confused-deputy bug (M05).

</details>

<details>
<summary><strong>Q8</strong>: show the answer</summary>

**B.** Each added agent adds calls, tokens and latency. A baseline turns "the multi-agent version is better" into a measurable claim you can check against its extra cost. **A** and **C** are false: models don't learn from your runs, and tracing needs no data. **D** gets it backwards: five cases can't prove anything is good enough to ship (M04).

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
