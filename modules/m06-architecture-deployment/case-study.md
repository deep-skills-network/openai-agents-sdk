# Case study M06 · FS-OPS-06 (proposed) · "Big questions break the demo"

`Format: incident replay · Tier: T1 → T2 · Time: 30 min`

## Context

A learner deploys the assistant to Vercel Hobby in live mode for a client demo. To "get
better answers" they set `RA_MAX_SEARCHES=12`, `RA_MAX_REFINEMENTS=4` and
`RA_RUN_TIMEOUT_S=600`.

## Timeline (client voice)

- "Short questions work. Anything comparative shows the spinner for five minutes, then an error page."
- "When it fails we get nothing, not even a partial answer, and it still seems to cost money."

## Telemetry pack

Vercel runtime log (abridged; note Hobby keeps runtime logs for only 1 hour)

```
POST /api/research 200  duration=38.2s
POST /api/research 504  FUNCTION_INVOCATION_TIMEOUT duration=300.0s
POST /api/research 200  duration=71.9s
POST /api/research 504  FUNCTION_INVOCATION_TIMEOUT duration=300.0s
```

Application logs (`run.finished`) present for the 200s; **absent** for the 504s.

OpenAI usage dashboard: about 41,000 tokens per failed request.

`env` (Production)

```
RA_MODEL_PROVIDER=openai  RA_MAX_SEARCHES=12  RA_MAX_REFINEMENTS=4  RA_RUN_TIMEOUT_S=600
```

## Questions

1. **Observe:** what separates the failing requests from the succeeding ones?
2. **Hypotheses:** model latency, a source timing out, platform limit, cost cap.
3. **Isolate:** why is there no `run.finished` log for the failures, and why are tokens still spent?
4. **Root cause.**
5. **Fix:** configuration now; design change for longer research.
6. **Prevention:** a check that makes this misconfiguration impossible to deploy.

> Synthetic scenario based on documented Vercel Hobby limits (verified 2026-12-03).

## Reveal

<details>
<summary>Answer the questions above first, then open the reveal</summary>

- **Observe:** failures are exactly 300.0 s, comparative questions only (more searches, more refinements).
- **Isolate:** the platform kills the function at 300 s (`FUNCTION_INVOCATION_TIMEOUT`), so the app never reaches its own timeout (600 s), never logs `run.finished` and never streams a result; tokens spent before the kill are still billed.
- **Root cause:** application deadline set above the platform's hard limit, plus budgets that make long runs likely.
- **Fix:** `RA_RUN_TIMEOUT_S` ≤ 240; restore `RA_MAX_SEARCHES=5`, `RA_MAX_REFINEMENTS=2`; for longer research runs, use topology B (job + worker) on a host without the limit.
- **Prevention:** validate at start-up that `RA_RUN_TIMEOUT_S < platform limit − margin` when `VERCEL` is set (add a `Settings` validator); a deployment smoke test with a comparative query; alert on 504 rate. Ship JSON logs to a store with longer retention than Hobby's 1 hour.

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
