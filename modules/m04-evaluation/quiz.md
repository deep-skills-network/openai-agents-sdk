# M04 quiz — evaluation engineering

**Q1.** Your eval suite has 40 cases, all realistic happy-path questions. The system scores 98%. In production, the top complaint is answers to off-topic requests. What went wrong?
- A. The judge model is too lenient.
- B. 40 cases is too many.
- C. The dataset lacks out-of-scope and adversarial categories, so the suite cannot detect that failure.
- D. The thresholds are set too low.

**Q2.** You tune prompts for two weeks against `dev.jsonl` and `heldout.jsonl`, keeping changes that improve either. Pass rate is now 97% on both. What can you claim?
- A. Little about generalisation: the held-out set was used for tuning, so it's no longer held out.
- B. The system generalises to unseen questions at about 97%.
- C. The judge is calibrated.
- D. You can drop deterministic checks.

**Q3.** A judge agrees with human labels on 80% of 20 items. Humans pass 12 items, the judge passes 14. Why look at Cohen's kappa rather than raw agreement?
- A. Kappa is always higher.
- B. Kappa measures accuracy against ground truth.
- C. Raw agreement can't be computed on booleans.
- D. Raw agreement includes agreement expected by chance given each rater's pass rate; kappa corrects for it.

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
- A. Deterministic checks (schema, citations resolve, required sections, budget), because they are free, fast and certain, and they gate whether the judge's tokens are worth spending.
- B. The LLM judge, because it is the most comprehensive.
- C. Human review, because it is the gold standard.
- D. Pairwise comparison, because it removes bias.

---

## Answers

<details>
<summary><strong>Q1</strong>: show the answer</summary>

**C.** An eval suite can only catch failures it contains. 98% on happy paths says nothing about off-topic requests, because none were tested. The fix is coverage: out-of-scope, adversarial and fault categories. **A** and **D** would change the score, not what the suite can see. **B** is backwards.

</details>

<details>
<summary><strong>Q2</strong>: show the answer</summary>

**A.** Once you tune against a split, it stops being held out: you have selected prompts that fit it, so 97% is an optimistic estimate. Keep a split you never look at while tuning. **C** and **D** are unrelated claims.

</details>

<details>
<summary><strong>Q3</strong>: show the answer</summary>

**D.** Two raters who both pass most items agree often by chance. Here chance agreement is 0.6 × 0.7 + 0.4 × 0.3 = 0.54, so κ = (0.80 − 0.54) / (1 − 0.54) ≈ 0.57, which is only moderate. **A** is false (kappa is usually lower than raw agreement), **B** confuses agreement with accuracy, and **C** is false.

</details>

<details>
<summary><strong>Q4</strong>: show the answer</summary>

**B.** A false pass lets a bad release reach users; a false fail costs an engineer some time. For a release gate that asymmetry matters, so watch the "human ✗, judge ✓" cell. **C** ignores the asymmetry. **D** ignores that a high pass rate can be made of false passes.

</details>

<details>
<summary><strong>Q5</strong>: show the answer</summary>

**C.** 17/20 gives a 95% Wilson interval of about [0.64, 0.95] and 19/20 about [0.76, 0.99]. They overlap, so this data can't tell the prompts apart. Get more cases and compare per case (count the cases where only one prompt passes). **A** treats noise as signal, **B** is a guess, and **D** changes the instrument, not the sample size.

</details>

<details>
<summary><strong>Q6</strong>: show the answer</summary>

**A.** Cheap and certain first: deterministic checks are free, instant and never wrong about what they check, and a draft that fails them isn't worth judge tokens. The judge comes next, for qualities code can't check. **C** is the gold standard but far too slow for every change; **D** still relies on a model.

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
