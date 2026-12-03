# Case study M04 · FS-EVAL-04 · "The winner flips every time we run it"

`Format: incident replay · Tier: T2 (subtle) · Time: 30 min`

## Context

A team compares two writer prompts before a release. Their CI runs a 10-case live eval
nightly and posts the winner in Slack.

## Timeline (client voice)

- **Mon** "Prompt B wins, 9/10 vs 7/10. Shipping it Thursday."
- **Tue** "Weird, A won last night, 8/10 vs 7/10."
- **Wed** "Tied 8/10. Is the eval broken?"
- **Thu** (product lead) "Do we ship B or not? I need a yes or no."

## Telemetry pack

`nightly.csv`

```
night,prompt,passes,n,judge_model,temperature
Mon,A,7,10,gpt-6-luna,0.7
Mon,B,9,10,gpt-6-luna,0.7
Tue,A,8,10,gpt-6-luna,0.7
Tue,B,7,10,gpt-6-luna,0.7
Wed,A,8,10,gpt-6-luna,0.7
Wed,B,8,10,gpt-6-luna,0.7
```

`per-case results, Wed` (1 = pass)

```
case  A  B
c01   1  1
c02   1  1
c03   0  1
c04   1  0
c05   1  1
c06   1  1
c07   0  0
c08   1  1
c09   1  1
c10   1  1
```

## Questions

1. **Observe:** how big are the differences relative to the sample size?
2. **Hypotheses:** at least three (sampling noise, judge non-determinism, real difference, dataset too easy or too hard).
3. **Isolate:** compute 95% Wilson intervals for Monday's results. What do they say?
4. **Root cause.**
5. **Fix:** how you would decide between A and B (sample size, pairing, repeats, judge settings).
6. **Prevention:** what the CI report should always show.

> Synthetic data.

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
