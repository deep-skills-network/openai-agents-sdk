# M02 quiz — structured outputs, chaining and context

**Q1.** Your writer has `output_type=Report`. In live mode, 2% of runs fail with a validation error because `limitations` is missing. What is the best response?
- A. Make `limitations` optional so runs stop failing.
- B. Keep the field required, make its description explicit, and let the workflow retry once or fail the run visibly; track the failure rate.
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
- C. A subtle misreading (for example, a negative claim turned positive) that still produces plausible text.
- D. A rate-limit error.

**Q4.** You need `chosen` to be one of `options` in a `Recommendation` model. Which Pydantic feature is the right tool?
- A. `Field(pattern=...)` on `chosen`.
- B. A `model_validator(mode="after")` comparing the two fields.
- C. Two separate models.
- D. A post-processing step in the UI.

**Q5.** The writer's input contains each evidence snippet twice. Halving it would cut writer input tokens by about 40%. What should you check before shipping that change?
- A. Nothing. Fewer tokens is always better.
- B. That the eval suite's grounding and quality checks still pass, because the change alters what the writer can see.
- C. That the model's context window is large enough.
- D. That the Pydantic schema still validates.

**Q6.** Why are researcher agents configured with `tool_choice="required"` and `reset_tool_choice=True`?
- A. To make them faster.
- B. To force exactly one search before answering, then allow a final answer instead of looping on forced tool calls.
- C. Because structured outputs need tools.
- D. To disable parallel tool calls.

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
