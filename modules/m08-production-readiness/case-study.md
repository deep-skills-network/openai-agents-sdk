# Case study M08 · FS-OPS-01 · "Since Friday it won't recommend anything"

`Format: incident replay + postmortem · Tier: T1/T2 · Time: 45 min`

## Context

The research assistant is used by solution architects to prepare client options. On Friday
evening a senior engineer pushed a "tiny wording fix" straight to `main` to make briefs
"less pushy" before a client demo.

## Timeline (client voice)

- **Mon 09:10** "Every comparison brief ends without a recommendation now. I had to write them myself."
- **Mon 09:40** "Is this a new policy? Nobody told us."

## Telemetry pack

`deploy-history.md`

```
Fri 18:42  a91c0e2  "tone down recommendations [skip ci]"  → production (direct push to main)
Thu 11:05  77de413  "add papers source retries"           → production (PR #212, CI green, eval gate 100%)
```

`git show a91c0e2 -- src/research_assistant/prompts.py`

```diff
-answer the question, a 'Trade-offs' section, and for comparative questions a 'Recommendation'
-section. {CITATION_RULE}
+answer the question and a 'Trade-offs' section. Avoid recommending a specific option.
+{CITATION_RULE}
```

`PROMPT_VERSION` in both commits: `2026.11.6`

Eval report you ran locally on Monday against `a91c0e2` (dev set, evaluator)

```
| evaluator | 20 | 70% | ... |
Failed: dev-001, dev-003, dev-006, dev-008, dev-018, dev-019  sections: missing ['Recommendation']
```

## Questions

1. **Scope and impact:** who is affected, since when?
2. **Detection:** why did no automated check fire on Friday?
3. **Isolate:** the exact change, and why run records couldn't distinguish good from bad runs.
4. **Immediate action** and its order.
5. **Fixes:** process and code (at least three).
6. **Postmortem:** write it in the runbook template (half a page).

> Synthetic scenario. The scripted-mode eval in this repo reproduces the failure pattern.

## Reveal

<details>
<summary>Answer the questions above first, then open the reveal</summary>

- **Scope:** all comparative briefs since Fri 18:42 (deploy `a91c0e2`).
- **Detection gap:** `[skip ci]` plus a direct push to `main` bypassed the eval gate that would have failed at 70%. No SLI covered "recommendation present" in production.
- **Isolate:** the diff removes the Recommendation requirement. `PROMPT_VERSION` wasn't bumped, so run records from good and bad prompts look identical.
- **Immediate:** roll back (promote Thursday's deployment), tell users the issue is fixed, then investigate.
- **Fixes:** branch protection with required status checks (CI cannot be skipped for `main`); CODEOWNERS on `prompts.py`; a unit test that `PROMPT_VERSION` changes whenever `prompts.py` changes (compare against the last released hash); a live SLI sampling "required sections present" for comparative queries. Product decision: if "less pushy" is desired, change the requirement explicitly and update the eval cases and the client's expectations.
- **Postmortem must say:** what users saw; detection came from users (bad); root cause = ungated behaviour change; silent because no production quality SLI and no version bump; preventions above with owners and dates.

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
