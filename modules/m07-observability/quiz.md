# M07 quiz — observability, cost and AgentOps

**Q1.** Dashboards show a 99.6% success rate and normal latency. Users complain that briefs "lack GitHub projects lately". Which signal would have caught it earliest?
- A. HTTP 5xx rate.
- B. Degraded-run rate and per-source failure rate.
- C. CPU utilisation.
- D. Average output tokens.

**Q2.** You add OpenTelemetry export for agent spans. Your security team objects. What is their most likely concern, and the fix?
- A. OTel is slow; sample 1% of traces.
- B. Spans may carry prompts, tool inputs and outputs with user or confidential data; export without sensitive payloads (`trace_include_sensitive_data=False`) and redact.
- C. OTel needs root access; run it in a sidecar.
- D. Trace ids are predictable; randomise them.

**Q3.** After a minor release, cost per run rises by about half while model calls and tokens per run are unchanged. Which is the most likely cause?
- A. The provider raised prices.
- B. The prompt-cache hit rate collapsed, so cached input is now billed at the full rate.
- C. More users.
- D. The evaluator loop runs more often.

**Q4.** Why exclude `rejected` runs from the success-rate SLI?
- A. To make the number look better.
- B. A correct refusal (out of scope, unsafe input) is the system working as designed; counting it as failure would penalise good guardrails and hide real outages among noise.
- C. Rejected runs have no run id.
- D. Rejected runs cost nothing.

**Q5.** A trace shows the Writer span taking 61% of a run's tokens. What is the first optimisation to try?
- A. Switch every agent to a cheaper model.
- B. Reduce what the writer sees (duplicate evidence, long snippets) and re-run the eval gate to confirm quality holds.
- C. Remove the writer and concatenate findings.
- D. Add a second writer in parallel.

**Q6.** Vercel Hobby keeps runtime logs for one hour. Your incident started four hours ago. What should have been in place?
- A. Longer Vercel log retention on Hobby.
- B. Structured JSON logs shipped to an external log store (or the run store queried by run id), with SLI alerts so you hear about it within minutes.
- C. Printing logs to the browser console.
- D. Nothing; reproduce it locally.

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
