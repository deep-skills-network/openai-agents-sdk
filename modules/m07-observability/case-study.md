# Case study M07 · FS-COST-03 · "Costs jumped after a minor release"

`Format: incident replay · Tier: T2 (subtle) · Time: 30–40 min`

## Context

Live deployment on `gpt-6-luna`. Release 3.1.0 on 24 Nov was described as "minor:
better freshness in briefs". The eval gate passed; quality is unchanged.

## Timeline (client voice)

- **1 Dec** (finance) "Research tool spend is up about 55% week on week. Usage is flat."
- **1 Dec** (platform) "Tokens per run look the same. Same number of model calls. Weird."

## Telemetry pack

`daily_usage.csv` (from `run.finished` + provider usage export)

```
date,runs,avg_model_calls,avg_input_tokens,avg_cached_input_tokens,avg_output_tokens,avg_cost_usd
2026-11-22,1210,15.8,52100,33900,6900,0.00561
2026-11-23,1185,15.9,52400,34200,6950,0.00564
2026-11-24,1230,15.8,52300,0,6920,0.00869
2026-11-25,1198,15.9,52500,0,6980,0.00874
```

`git diff 3.0.4..3.1.0 -- src/research_assistant/team.py` (abridged)

```diff
 def writer(models):
     return Agent(
         name="Writer",
-        instructions=prompts.WRITER,
+        instructions=f"Today is {datetime.now().isoformat()}.\n" + prompts.WRITER,
```

Pricing (gpt-6-luna, per 1M tokens, checked 2026-12-03): input $0.10, cached input $0.01, output $0.50.

## Questions

1. **Observe:** what changed in the data on 24 Nov, and what did not?
2. **Hypotheses:** price change, more calls, longer prompts, cache behaviour.
3. **Isolate:** recompute the cost per run before and after from the table. Does the cache explain the difference?
4. **Root cause:** why does that one-line diff matter?
5. **Fix:** keep the freshness feature without the cost.
6. **Prevention:** metric, alert and a review rule.

> Synthetic numbers; the prompt-caching mechanism (an identical prefix is required for cache hits) is real.

## Reveal

<details>
<summary>Answer the questions above first, then open the reveal</summary>

- **Observe:** from 24 Nov, cached input tokens fall from about 34k to 0 per run; calls, input and output tokens are unchanged.
- **Isolate:** before: (52,100 − 33,900) × $0.10/M + 33,900 × $0.01/M + 6,900 × $0.50/M ≈ $0.00561. After: 52,300 × $0.10/M + 6,920 × $0.50/M ≈ $0.00869. That is +55% from cache loss alone, with no other change.
- **Root cause:** prompt caching reuses an **identical prefix**. A timestamp at the *start* of the writer instructions makes every prefix unique, so the cache never hits.
- **Fix:** keep static instructions first and identical; put dynamic content (date, user query, evidence) at the end of the input. A date at day granularity is fine if it's at the end.
- **Prevention:** track the `cached_input_tokens / input_tokens` ratio per agent and alert on a drop; include cached tokens in `run.finished` (this repo's `RunBudget` already records them); review rule: "no dynamic values in instructions prefixes"; cost-per-run regression check in the release gate (your `detect_regression`).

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
