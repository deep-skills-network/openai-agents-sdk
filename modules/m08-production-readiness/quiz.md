# M08 quiz — production readiness

**Q1.** Which change most needs the eval gate rather than unit tests alone?
- A. Renaming a private helper function.
- B. Editing the writer's instructions to "be more concise".
- C. Adding a type hint.
- D. Updating the README.

**Q2.** Production pins `RA_OPENAI_MODEL=gpt-6-luna`. The provider later offers dated snapshots. Why does your versioning ADR prefer an explicit snapshot when one exists?
- A. Snapshots are cheaper.
- B. A name that can be repointed lets behaviour change under you with no deploy; a fixed snapshot makes model changes deliberate, versioned and gated.
- C. Snapshots have bigger context windows.
- D. It's required for tracing.

**Q3.** Candidate pass rate is 96% (threshold 95%); production's is 100%. Cost is unchanged. Ship?
- A. Yes: it is above the threshold.
- B. No, not yet: a 4-point regression against production needs explaining, even above the absolute threshold.
- C. Yes, and raise the threshold later.
- D. Only if the judge agrees.

**Q4.** After a bad prompt release, what comes first?
- A. Find the root cause.
- B. Roll back to the last good deployment to stop user impact, then investigate.
- C. Write the postmortem.
- D. Add an eval case.

**Q5.** What makes a postmortem useful for an AI system specifically?
- A. Naming who made the change.
- B. Explaining the mechanism and *why the failure was silent*, then adding an automated detection (eval case, alert or gate).
- C. Attaching all raw traces.
- D. Concluding that "the model was wrong".

**Q6.** A CI run takes 14 minutes, mostly the live eval. Developers start skipping CI. Best fix?
- A. Remove evals from CI.
- B. Run the offline scripted gate on every PR (fast, free) and the bounded live eval on release branches or manually, with a budget.
- C. Run CI only weekly.
- D. Make the live eval asynchronous and ignore its result.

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
