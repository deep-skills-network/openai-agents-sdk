# M07 quiz — observability, cost and AgentOps

**Q1.** Dashboards show a 99.6% success rate and normal latency. Users complain that briefs "lack GitHub projects lately". Which signal would have caught it earliest?
- A. HTTP 5xx rate.
- B. CPU utilisation.
- C. Average output tokens.
- D. Degraded-run rate and per-source failure rate.

**Q2.** You add OpenTelemetry export for agent spans. Your security team objects. What is their most likely concern, and the fix?
- A. OTel is slow; sample 1% of traces.
- B. Spans may carry prompts, tool inputs and outputs with user or confidential data; export without sensitive payloads (`trace_include_sensitive_data=False`) and redact.
- C. OTel needs root access; run it in a sidecar.
- D. Trace ids are predictable; randomise them.

**Q3.** After a minor release, cost per run rises by about half while model calls and tokens per run are unchanged. Which is the most likely cause?
- A. The prompt-cache hit rate collapsed, so cached input is now billed at the full rate.
- B. The provider raised prices.
- C. More users.
- D. The evaluator loop runs more often.

**Q4.** Why exclude `rejected` runs from the success-rate SLI?
- A. To make the number look better.
- B. Rejected runs have no run id.
- C. A correct refusal (out of scope, unsafe input) is the system working as designed; counting it as failure would penalise good guardrails and hide real outages among noise.
- D. Rejected runs cost nothing.

**Q5.** A trace shows the Writer span taking 61% of a run's tokens. What is the first optimisation to try?
- A. Switch every agent to a cheaper model.
- B. Reduce what the writer sees (duplicate evidence, long snippets) and re-run the eval gate to confirm quality holds.
- C. Remove the writer and concatenate findings.
- D. Add a second writer in parallel.

**Q6.** Vercel Hobby keeps runtime logs for one hour. Your incident started four hours ago. What should have been in place?
- A. Longer Vercel log retention on Hobby.
- B. Printing logs to the browser console.
- C. Nothing; reproduce it locally.
- D. Structured JSON logs shipped to an external log store (or the run store queried by run id), with SLI alerts so you hear about it within minutes.

---

## Answers

<details>
<summary><strong>Q1</strong>: show the answer</summary>

**D.** When one source quietly fails, runs still succeed on the others, so success rate and latency stay green. The degraded-run rate and per-source failure and empty-result rates move first. **A**: there are no 5xx errors. **B** is unrelated. **C** may drift, but slowly and ambiguously.

</details>

<details>
<summary><strong>Q2</strong>: show the answer</summary>

**B.** Spans can carry prompts and tool inputs and outputs, which include user questions and retrieved content. Export without sensitive payloads (`trace_include_sensitive_data=False`) and redact what remains. **A**, **C** and **D** aren't the real risk.

</details>

<details>
<summary><strong>Q3</strong>: show the answer</summary>

**A.** Same calls and tokens but a higher bill means you are paying a higher price per token. Cached input is billed at a tenth of the normal rate, so losing cache hits raises cost without changing token counts. A typical cause is a dynamic value (such as a timestamp) at the start of the instructions. **B** would be announced and would hit everyone, **C** changes total cost but not cost per run, and **D** would change the call count.

</details>

<details>
<summary><strong>Q4</strong>: show the answer</summary>

**C.** A correct refusal is the guardrail doing its job. Counting it as a failure penalises good guardrails and buries real outages in noise, so track the rejection rate separately. **A** is the cynical reading; **B** and **D** are false or beside the point.

</details>

<details>
<summary><strong>Q5</strong>: show the answer</summary>

**B.** Context engineering first: the writer sees every evidence snippet (twice, in this app), so trimming its input cuts the biggest cost without changing models. Then re-run the eval gate to prove quality held. **A** risks quality in every role for a smaller saving, **C** drops the step users value, and **D** doubles the cost.

</details>

<details>
<summary><strong>Q6</strong>: show the answer</summary>

**D.** You need logs that outlive the platform's retention, and alerts that fire within minutes. Structured JSON logs shipped to an external store (searchable by `run_id`), plus SLI alerts, give you both. **A** isn't available on Hobby, **B** is useless to operators, and **C** is hope, not observability.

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
