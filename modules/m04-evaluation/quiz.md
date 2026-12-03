# M04 quiz — evaluation engineering

**Q1.** Your eval suite has 40 cases, all realistic happy-path questions. The system scores 98%. In production, the top complaint is answers to off-topic requests. What went wrong?
- A. The judge model is too lenient.
- B. The dataset lacks out-of-scope and adversarial categories, so the suite cannot detect that failure.
- C. 40 cases is too many.
- D. The thresholds are set too low.

**Q2.** You tune prompts for two weeks against `dev.jsonl` and `heldout.jsonl`, keeping changes that improve either. Pass rate is now 97% on both. What can you claim?
- A. The system generalises to unseen questions at about 97%.
- B. Little about generalisation: the held-out set was used for tuning, so it's no longer held out.
- C. The judge is calibrated.
- D. You can drop deterministic checks.

**Q3.** A judge agrees with human labels on 80% of 20 items. Humans pass 12 items, the judge passes 14. Why look at Cohen's kappa rather than raw agreement?
- A. Kappa is always higher.
- B. Raw agreement includes agreement expected by chance given each rater's pass rate; kappa corrects for it.
- C. Kappa measures accuracy against ground truth.
- D. Raw agreement can't be computed on booleans.

**Q4.** For a release gate, which judge error is most dangerous?
- A. Failing briefs that humans would pass (false fail).
- B. Passing briefs that humans would fail (false pass).
- C. Both are equally dangerous.
- D. Neither matters if the pass rate is high.

**Q5.** Prompt B scores 19/20 and prompt A 17/20 on the same 20 cases. 95% Wilson intervals overlap substantially. Best next step?
- A. Ship B. It's 10 points better.
- B. Ship A. Fewer changes are safer.
- C. Run more cases (and a paired comparison per case) before deciding.
- D. Switch to a larger judge model.

**Q6.** Which check should run first in an eval pipeline, and why?
- A. The LLM judge, because it is the most comprehensive.
- B. Deterministic checks (schema, citations resolve, required sections, budget), because they are free, fast and certain, and they gate whether the judge's tokens are worth spending.
- C. Human review, because it is the gold standard.
- D. Pairwise comparison, because it removes bias.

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
