# Case study M03 · FS-LAT-01 · "It got 3× slower after we added a feature"

`Format: incident replay · Tier: T2 (subtle) · Time: 30 min`

## Context

A team ships the research assistant inside an internal developer portal. Release 2.4 added
a papers source and a "production experience" search angle. No errors; quality improved.

## Timeline of complaints (client voice)

- "Research used to come back in about 12 seconds. Now I go and get coffee."
- "The spinner sometimes times out the portal's 60 s gateway."

## Telemetry pack

`p95_duration_s by release`

```
release  workflow  searches  p95_duration_s  avg_model_calls
2.3      chain     4         12.8            10.0
2.4      chain     7         38.5            16.1
```

`span waterfall` (run 51ab, release 2.4; offsets in seconds from run start)

```
type      name                 start   end
agent     Planner               0.0     1.9
agent     Web Researcher        1.9     6.8
function  search_web            2.6     5.9
agent     Web Researcher        6.8    11.5
function  search_web            7.4    10.6
agent     GitHub Researcher    11.5    16.4
function  search_github        12.1    15.5
agent     Papers Researcher    16.4    22.0
function  search_papers        17.0    21.1
agent     Web Researcher       22.0    26.6
agent     GitHub Researcher    26.6    31.0
agent     Papers Researcher    31.0    35.8
agent     Writer               35.8    39.2
```

## Questions

1. **Observe:** what changed between 2.3 and 2.4, and what didn't?
2. **Hypotheses:** provider latency, a slow source, more work, sequential execution, retries.
3. **Isolate:** what does the waterfall's shape tell you? Is any single span abnormal?
4. **Root cause.**
5. **Fix:** estimate the new p95 if research runs with `max_concurrency=4`.
6. **Prevention:** a latency budget test, and what you would alert on.

> Synthetic timings, shaped like this repository's `chain` workflow with slow sources.

## Reveal

<details>
<summary>Answer the questions above first, then open the reveal</summary>

- **Observe:** searches went from 4 to 7; no span is individually slow (each researcher takes about 4.5–5.6 s, as before).
- **Isolate:** the waterfall is a staircase: each researcher starts only when the previous one ends. Total ≈ planner + Σ researchers + writer.
- **Root cause:** the `chain` pattern executes independent research tasks sequentially; adding tasks adds latency linearly.
- **Fix:** switch the research stage to bounded parallel fan-out (`parallel`/`evaluator` workflows). Estimate: planner 1.9 s + ⌈7/4⌉ = 2 waves × about 5 s + writer 3.4 s ≈ 15 s.
- **Prevention:** a latency budget test in scripted mode with simulated per-search delay (assert research stage time < n_waves × delay + slack); per-span latency SLO; alert on p95 per workflow and on searches per run.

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
