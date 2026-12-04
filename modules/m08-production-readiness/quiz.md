# M08 quiz — production readiness

**Q1.** Which change most needs the eval gate rather than unit tests alone?
- A. Editing the writer's instructions to "be more concise".
- B. Renaming a private helper function.
- C. Adding a type hint.
- D. Updating the README.

**Q2.** Production pins `RA_OPENAI_MODEL=gpt-6-luna`. The provider later offers dated snapshots. Why does your versioning ADR prefer an explicit snapshot when one exists?
- A. Snapshots are cheaper.
- B. Snapshots have bigger context windows.
- C. It's required for tracing.
- D. A name that can be repointed lets behaviour change under you with no deploy; a fixed snapshot makes model changes deliberate, versioned and gated.

**Q3.** Candidate pass rate is 96% (threshold 95%); production's is 100%. Cost is unchanged. Ship?
- A. Yes: it is above the threshold.
- B. No, not yet: a 4-point regression against production needs explaining, even above the absolute threshold.
- C. Yes, and raise the threshold later.
- D. Only if the judge agrees.

**Q4.** After a bad prompt release, what comes first?
- A. Find the root cause.
- B. Write the postmortem.
- C. Roll back to the last good deployment to stop user impact, then investigate.
- D. Add an eval case.

**Q5.** What makes a postmortem useful for an AI system specifically?
- A. Naming who made the change.
- B. Attaching all raw traces.
- C. Concluding that "the model was wrong".
- D. Explaining the mechanism and *why the failure was silent*, then adding an automated detection (eval case, alert or gate).

**Q6.** A CI run takes 14 minutes, mostly the live eval. Developers start skipping CI. Best fix?
- A. Run the offline scripted gate on every PR (fast, free) and the bounded live eval on release branches or manually, with a budget.
- B. Remove evals from CI.
- C. Run CI only weekly.
- D. Make the live eval asynchronous and ignore its result.

---

## Answers

<details>
<summary><strong>Q1</strong>: show the answer</summary>

**A.** Editing instructions changes behaviour with no code-level signal: types and unit tests still pass. Only an eval run shows whether briefs got better or worse. **B**, **C** and **D** don't change behaviour.

</details>

<details>
<summary><strong>Q2</strong>: show the answer</summary>

**D.** A model name the provider can repoint lets behaviour change under you without a deploy. A fixed snapshot makes every model change a deliberate, versioned and gated release. Check whether the model you use offers dated snapshots. **A**, **B** and **C** aren't the reason.

</details>

<details>
<summary><strong>Q3</strong>: show the answer</summary>

**B.** Absolute thresholds catch disasters; comparison with production catches decline. A 4-point drop needs an explanation (noise, a real regression, or a changed dataset) before you ship. **A** and **C** ignore the regression; **D** hands the decision to an instrument you haven't calibrated.

</details>

<details>
<summary><strong>Q4</strong>: show the answer</summary>

**C.** Mitigate first: roll back to the last good deployment to stop user impact, then investigate without that pressure. Root cause (**A**), the postmortem (**B**) and the new eval case (**D**) all come after.

</details>

<details>
<summary><strong>Q5</strong>: show the answer</summary>

**D.** AI failures are often silent, so a useful postmortem explains the mechanism, explains why nothing alerted, and adds an automated detection. **A** breaks blamelessness, **B** is raw material rather than analysis, and **C** is not a root cause.

</details>

<details>
<summary><strong>Q6</strong>: show the answer</summary>

**A.** Tier the gates: the fast, free scripted gate on every PR keeps feedback quick, and the bounded live eval runs where it matters (releases, or on demand) with a budget. **B** and **C** remove protection; **D** runs a check nobody acts on.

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
