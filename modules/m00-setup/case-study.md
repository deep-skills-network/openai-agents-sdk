# Case study M00 · FS-OPS-02 · "It worked on Friday"

`Format: incident replay · Tier: T2 (subtle) · Time: 30 min`

## Context

A five-person platform team runs an internal research assistant built on an agent SDK. The
service is redeployed from a fresh build every Monday. Nothing in the application code
changed last week.

## Timeline of complaints (client voice)

- **Mon 09:40** "Briefs look cut off mid-sentence. Maybe one in six?"
- **Mon 11:15** "The evaluator keeps rejecting drafts for 'missing sections' that are clearly in the prompt."
- **Mon 14:05** "Costs look normal, latency looks normal. It just reads worse."

## Telemetry pack

`deploy-history.md`

```
2026-11-27 (Fri)  build 412  app 1.8.3  "no app changes"   image digest sha256:…9f1
2026-11-30 (Mon)  build 413  app 1.8.3  "weekly rebuild"   image digest sha256:…b07
```

`pip-freeze-diff.txt` (build 412 → 413)

```
- openai-agents==0.25.4
+ openai-agents==0.26.1
- openai==3.58.0
+ openai==3.61.2
  pydantic==2.14.4
```

`pyproject.toml` (excerpt)

```toml
dependencies = ["openai-agents>=0.25", "pydantic>=2.10"]
```

`runs.csv` (sample, synthetic)

```
build,run_id,status,output_tokens,report_chars,evaluator_verdict
412,a01,succeeded,2410,9120,accept
412,a02,succeeded,2290,8870,accept
413,b01,succeeded,1024,3980,revise
413,b02,succeeded,2380,9010,accept
413,b03,succeeded,1024,4011,revise
413,b04,succeeded,1024,3902,revise
```

## Questions

1. **Scope:** which runs are affected, and what do they have in common?
2. **Top three hypotheses** across layers (prompt, model, dependency, config, infra).
3. **Evidence** for and against each, using only the pack.
4. **Root cause:** the most likely mechanism.
5. **Fix:** the smallest safe change today.
6. **Prevention:** one automated check that would have caught this before Monday.

Write your answers, then compare with the reveal at the end.

> This scenario is synthetic. Version numbers are illustrative; the failure mode is real.

## Reveal

<details>
<summary>Answer the questions above first, then open the reveal</summary>

**Scope:** only build 413 runs, and only those with `output_tokens == 1024` exactly (3 of 4 sampled).
A hard ceiling at a round number is a configuration limit, not model behaviour.

**Hypotheses:** (1) dependency upgrade changed a default; (2) prompt changed; (3) provider-side model update; (4) infra/timeouts truncating streams.

**Evidence:** no app or prompt change (deploy history); identical image recipe but different resolved versions (freeze diff) because `pyproject` uses `>=` and no lockfile; the exact 1024 ceiling suggests a default `max_tokens`/`max_output_tokens` introduced or changed by the SDK upgrade. A provider update (3) would not produce an exact round-number ceiling. Infra truncation (4) would show errors or varying lengths.

**Root cause:** unpinned dependencies resolved to a newer SDK whose default output limit differs; long briefs are truncated, and the evaluator rejects the truncated drafts.

**Fix:** roll back to build 412's image, or set the output limit explicitly in `ModelSettings`; then commit a lockfile.

**Prevention:** commit `uv.lock`, install with `uv sync --locked` in CI and the Dockerfile; add an eval check on report completeness (required sections present, output not ending mid-sentence) and an alert on output-token distributions hitting a hard ceiling.

**Common wrong paths:** blaming the model provider; increasing the timeout; editing the prompt to say "write longer".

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
