# Case study M02 · FS-COST-05 (proposed) · "The bill tripled when we added papers"

`Format: incident replay · Tier: T2 (subtle) · Time: 30 min`

## Context

An internal platform team runs a chain-style research assistant (plan → research → write).
On 12 Nov they enabled a third source, scholarly papers. Their research quality score went
*up* slightly. Everyone was pleased until the monthly invoice arrived.

## Timeline of complaints (client voice)

- **1 Dec** (finance) "AI spend for the research tool is 3.1× October. Traffic is up only 15%."
- **1 Dec** (platform lead) "Latency p95 went from 41 s to 96 s. We assumed the provider was slow."

## Telemetry pack

`weekly_metrics.csv`

```
week,runs,avg_searches,avg_model_calls,avg_input_tokens,avg_cost_usd,p95_duration_s
2026-W44,1180,5.0,12.1,7400,0.0019,41
2026-W45,1215,5.0,12.0,7350,0.0019,40
2026-W46,1290,8.7,19.6,15900,0.0047,88
2026-W47,1350,9.0,20.1,16800,0.0050,96
```

`planner prompt` (v2026.11.2, the version in production)

```
You plan research. Produce focused search tasks... Do not exceed max_tasks.
```

`plan step` (production code, abridged)

```python
result = await run_agent(planner, json.dumps({"query": q, "sources": sources, "max_tasks": 5}))
tasks = result.final_output.tasks
return tasks
```

`sample plan` (run 9f02, 3 sources)

```
web:…comparison  web:…production experience  web:…limitations
github:…github   github:…library python
papers:…survey   papers:…evaluation study   papers:…benchmarks   papers:…case study
```

## Questions

1. **Scope:** is this all runs, or a subset? What changed in W46?
2. **Hypotheses:** at least three (provider pricing, traffic mix, plan size, refinement loop, retries).
3. **Isolate:** which metric moved first, and which code line allows it?
4. **Root cause.**
5. **Fix:** smallest change, and how you'd confirm it on the eval suite.
6. **Prevention:** a test, an eval check and an alert.

> Synthetic scenario. FS-COST-05 is a proposed addition to the failure library.

## Reveal

<details>
<summary>Answer the questions above first, then open the reveal</summary>

- **Scope:** all runs from W46 (the papers source was enabled on 12 Nov).
- **Isolate:** `avg_searches` jumped from 5.0 to about 9 first; model calls and input tokens followed (one researcher call per search, plus a larger writer input). Latency rose because the chain is sequential.
- **Root cause:** `max_tasks` was only stated in the prompt. With three sources, the planner produced 3+2+4 tasks; the code returned them all.
- **Fix:** truncate in code (`RunBudget.allowed_searches`) and warn when trimming; consider a per-source cap; switch to parallel research for latency (M03).
- **Confirm:** eval suite pass rate unchanged, `searches <= max_searches` check (the `budget` evaluator), cost per run back near the W45 level.
- **Prevention:** unit test that an over-planning planner is truncated (`test_planner_overplanning_is_capped_by_budget`); eval `budget` check; alert on `avg_searches` or cost per run above baseline + 20%.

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
