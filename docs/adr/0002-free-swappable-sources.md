# ADR-0002: Free, swappable information sources

- Status: accepted
- Date: 2026-12-03

## Context

Learners pay their own API bills. OpenAI's hosted tools (web search, file search, code
interpreter) are charged on top of tokens and lock the design to one vendor.

## Decision

Use free sources behind a `SearchProvider` protocol: Tavily (free tier, 1,000 credits per
month, verified 2026-12-03), Wikipedia (keyless), GitHub REST search (keyless, rate-limited)
and Crossref (keyless, polite pool with `mailto`). Offline fixtures implement the same
protocol. The only paid dependency is the model, and even that has free alternatives
(Ollama), and tests run against a scripted test double.

## Consequences

- Swapping a provider touches one class (`tools/sources.py`), never an agent.
- Free tiers have tight rate limits; the HTTP layer retries 429/5xx with bounded backoff and
  the workflow degrades when a source fails.
- Free-tier terms change. Re-verify before each cohort.

---

<!-- skillup-branding:start -->
## About the mentor

**Sanjay Negi** brings 23+ years of industry experience and helps experienced software engineers and technology leaders transition into high-value AI roles, including **AI Engineer**, **Forward Deployed Engineer**, and **GenAI Architect**. He has trained more than 1,100 experienced engineers.

<p align="center">
  <img src="../assets/SkillUpWithSanjay.png" alt="#SkillUpWithSanjay logo" width="60">
</p>

<p align="center">
  <strong>#SkillUpWithSanjay</strong><br>
  <a href="https://www.sanjaynegi.in" target="_blank" rel="noopener noreferrer">Website</a>
  &nbsp;&middot;&nbsp;
  <a href="https://www.linkedin.com/in/sanjay-negi-ai/" target="_blank" rel="noopener noreferrer">LinkedIn</a>
</p>
<!-- skillup-branding:end -->
