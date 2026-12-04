# M02 quiz — structured outputs, chaining and context

**Q1.** Your writer has `output_type=Report`. In live mode, 2% of runs fail with a validation error because `limitations` is missing. What is the best response?
- A. Keep the field required, make its description explicit, and let the workflow retry once or fail the run visibly; track the failure rate.
- B. Make `limitations` optional so runs stop failing.
- C. Parse the raw text with regular expressions when validation fails.
- D. Switch to free-text output and post-process it.

**Q2.** The planner prompt says "at most 5 searches". After a prompt refactor, some runs do 9 searches and the bill rises 60%. Where should the limit have lived?
- A. In a stronger prompt: "NEVER exceed 5 searches".
- B. In the model settings as `max_tokens`.
- C. In code that truncates the plan and refuses further searches, with a warning when it trims.
- D. In the evaluator agent, which rejects over-long plans.

**Q3.** A chain passes the previous agent's full output to the next one as free text. Which failure is most likely to go unnoticed?
- A. A network timeout.
- B. A Python exception in the tool.
- C. A rate-limit error.
- D. A subtle misreading (for example, a negative claim turned positive) that still produces plausible text.

**Q4.** You need `chosen` to be one of `options` in a `Recommendation` model. Which Pydantic feature is the right tool?
- A. `Field(pattern=...)` on `chosen`.
- B. A `model_validator(mode="after")` comparing the two fields.
- C. Two separate models.
- D. A post-processing step in the UI.

**Q5.** The writer's input contains each evidence snippet twice. Halving it would cut writer input tokens by about 40%. What should you check before shipping that change?
- A. Nothing. Fewer tokens is always better.
- B. That the model's context window is large enough.
- C. That the eval suite's grounding and quality checks still pass, because the change alters what the writer can see.
- D. That the Pydantic schema still validates.

**Q6.** Why are researcher agents configured with `tool_choice="required"` and `reset_tool_choice=True`?
- A. To force exactly one search before answering, then allow a final answer instead of looping on forced tool calls.
- B. To make them faster.
- C. Because structured outputs need tools.
- D. To disable parallel tool calls.

---

## Answers

<details>
<summary><strong>Q1</strong>: show the answer</summary>

**A.** The missing field is a real defect (readers need limitations), so keep the contract and make the failure visible and bounded: a clearer field description (descriptions are prompt text), one retry, then a visible failure, and a tracked rate so you notice if it climbs. **B** hides the problem by deleting the requirement. **C** and **D** throw the contract away and bring back silent parsing errors.

</details>

<details>
<summary><strong>Q2</strong>: show the answer</summary>

**C.** Prompts request; code enforces. A limit that matters for cost belongs in code that truncates the plan and warns when it trims (`RunBudget.allowed_searches`). **A** is still a request that a model or a refactor can break. **B** limits output tokens, not searches. **D** spends an extra model call to catch what one line of code catches for free.

</details>

<details>
<summary><strong>Q3</strong>: show the answer</summary>

**D.** Timeouts, exceptions and rate limits are loud: something raises and someone sees it. A misreading that still produces fluent text passes every technical check. That's why typed hand-offs (ids, enums, required fields) matter between stages: they make more of these errors loud.

</details>

<details>
<summary><strong>Q4</strong>: show the answer</summary>

**B.** The rule relates two fields, so it needs a validator that sees the whole model after the fields are parsed: `model_validator(mode="after")`. **A** checks one field against a fixed pattern and can't know `options`. **C** doesn't express the rule, and **D** enforces it too late, after the bad value has already flowed through the system.

</details>

<details>
<summary><strong>Q5</strong>: show the answer</summary>

**C.** Changing what the writer sees changes its behaviour, so it needs the same evidence as any behaviour change: re-run the eval gate, especially the grounding checks. **A** assumes fewer tokens can't hurt. **B** and **D** are true but beside the point: removing duplication doesn't affect the context window or the schema.

</details>

<details>
<summary><strong>Q6</strong>: show the answer</summary>

**A.** `tool_choice="required"` forces a tool call, which guarantees each researcher actually searches. Without `reset_tool_choice=True` the next turn is forced too, so the agent can loop until `max_turns`. Resetting after the first call lets it answer. **B**, **C** and **D** describe effects these settings don't have.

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
