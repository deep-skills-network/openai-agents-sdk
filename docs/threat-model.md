# Threat model (STRIDE-lite)

Assets: the owner's API budget and keys, users' queries, the integrity of reports, the
delivery channel.

| # | Threat | Vector | Mitigation in this repo | Residual risk / next step |
|---|---|---|---|---|
| T1 | Indirect prompt injection | Instructions hidden in search results or fetched pages | Content wrapped in `<untrusted_data>`; injection patterns neutralised and flagged; prompts state the data-not-instructions rule; tools have least privilege; delivery recipient fixed in config | Heuristics are bypassable; never give the research agents tools with side effects |
| T2 | Fabricated citations | Model invents sources | Deterministic `citation_problems` + SDK output guardrail; fail closed after one retry | Claims can still misrepresent a real source; the LLM judge and human review cover this partially |
| T3 | SSRF | Model asks `read_page` for internal URLs | https only, DNS resolution checked against private/link-local/reserved ranges, no redirects, size cap, tool input guardrail | DNS rebinding between check and connect; enforce egress at the network layer in production |
| T4 | Budget exhaustion (denial of wallet) | Anonymous traffic on a public demo | Access token, per-client rate limit, per-run cost/search/time caps, OpenAI dashboard limit | Rate limit is per instance on serverless; use a shared store or the platform WAF |
| T5 | Credential leakage | Keys pasted in queries, logged or sent to the model | Query screening rejects key-like strings; secrets live in `Settings` (`SecretStr`), never in model-visible context; `trace_include_sensitive_data=false` by default | Logs may still capture queries; apply retention and redaction policies |
| T6 | Unauthorised side effects | Model delivers reports on its own | `deliver_report` has `needs_approval=True`; idempotency key prevents duplicates on retry | Approval UX must show exactly what will be sent |
| T7 | Data leakage across users | Run records readable by others | Run lookups are scoped to the trusted `user_id` set by the API layer | Real multi-tenancy (auth, row-level isolation) is Level 2 |
| T8 | Supply chain | Malicious or drifting dependencies | `uv.lock` committed, CI installs `--locked`, small dependency set | Add dependency scanning (e.g. `pip-audit`) in Level 3 |

Re-run this table whenever a new tool, data source or integration is added.

---

<!-- skillup-branding:start -->
## About the mentor

**Sanjay Negi** brings 23+ years of industry experience and helps experienced software engineers and technology leaders transition into high-value AI roles, including **AI Engineer**, **Forward Deployed Engineer**, and **GenAI Architect**. He has trained more than 1,100 experienced engineers.

<p align="center">
  <img src="assets/SkillUpWithSanjay.png" alt="#SkillUpWithSanjay logo" width="60">
</p>

<p align="center">
  <strong>#SkillUpWithSanjay</strong><br>
  <a href="https://www.sanjaynegi.in" target="_blank" rel="noopener noreferrer">Website</a>
  &nbsp;&middot;&nbsp;
  <a href="https://www.linkedin.com/in/sanjay-negi-ai/" target="_blank" rel="noopener noreferrer">LinkedIn</a>
</p>
<!-- skillup-branding:end -->
