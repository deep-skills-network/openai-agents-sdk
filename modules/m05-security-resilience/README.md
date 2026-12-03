# M05 · Security, guardrails and resilient execution

`L05.1 · Red-team + break-fix · 3 h · Difficulty: medium-hard · Best run: live (≈ ₹3) · Local model: Ollama · No key: scripted mode`

## Why this matters in production

A research agent reads attacker-controllable text all day. If that text can steer the
agent, and the agent can act (fetch URLs, send email), you have built a confused deputy.
Meanwhile free-tier APIs fail, time out and rate-limit constantly. Production agents
assume both: hostile content and unreliable dependencies.

## Learning objectives

1. Build a **threat model** for an agent with tools and map each threat to a control.
2. Demonstrate **indirect prompt injection** and defend against it in layers.
3. Use SDK **input, output and tool guardrails**, and explain what a guardrail can't do.
4. Gate side effects behind **human approval** and make them **idempotent**.
5. Make runs degrade gracefully under **timeouts, rate limits and partial failure**.

## Prerequisites and setup

M04 complete. Optional: [Mailpit](https://mailpit.axllent.org/) for a local inbox
(`docker run -p 8025:8025 -p 1025:1025 axllent/mailpit`, then `RA_SMTP_HOST=localhost`).

## How to run this lab

This course is designed to be run against a real model. Set `RA_MODEL_PROVIDER=openai` (or `ollama`) as described in [docs/testing-modes.md](../../docs/testing-modes.md). Every lab also runs in **scripted mode** (a deterministic test double, no key needed), which shows the mechanics but is not evidence of model behaviour.

| Lab section | Best mode | Why |
|---|---|---|
| 2 Indirect prompt injection | **live** | Whether a real model resists injected text varies; that variance is the lesson |
| 3 Guardrails | scripted (forced for the fabrication cell) | A fabricated citation must be injected on cue |
| 4 Human approval | any | Scripted model drives the approval flow deterministically |
| 5 Fault matrix | either | Search faults inject the same way into live sources |

## Starter state

`exercise_m05.py`: `redact_secrets` and `is_public_destination` are stubs.

## Tasks

1. **Read `docs/threat-model.md`** and pick the two threats you consider highest risk for a public demo.
2. **Injection lab** (section 2): run with `web:inject`, first with the defended writer, then with the rule removed.
   *Done when* you've seen the injected claim reach the report and then disappear, and you know which layer stopped it.
3. **Guardrails** (section 3): trip the input, output (citation) and tool (SSRF) guardrails.
4. **Human in the loop** (section 4): approve and reject a delivery; retry a delivery and confirm nothing is sent twice.
5. **Resilience** (section 5): fault matrix with timeouts, 429s and total failure; record each run's status.
6. **Implement** `redact_secrets` and `is_public_destination`.
   *Done when* `uv run pytest modules/m05-security-resilience -m module` passes.

## Success criteria and autograder checks

- `redact_secrets` masks OpenAI-, Tavily- and GitHub-style tokens, AWS access key ids and bearer tokens, keeps surrounding text, and is idempotent.
- `is_public_destination` rejects non-https, credentials in URLs, and any host where **any** resolved address is private, loopback, link-local, reserved or multicast; it uses the injected resolver (no real DNS in tests).

## Hints

- **H1:** `guardrails.py` (`SECRET_RE`) and `tools/safe_fetch.py`.
- **H2:** one compiled regex per secret type and `re.sub`; `urllib.parse.urlsplit`, `ipaddress.ip_address(...).is_private` and friends.
- **H3:** for the resolver, loop over every address it returns. A single private address must fail the check, because an attacker controls DNS for their own domain.

## Stretch goals

- Add an **output URL allowlist**: reject reports linking to domains not present in the evidence.
- Make `research_parallel` retry a failed task once with a different query angle.

## Reflection questions

1. Why is "the model will ignore instructions in data" not a security boundary? What is?
2. What can still duplicate a delivery even with an idempotency ledger?

## What this teaches about production

Defence in depth: delimit untrusted data, give agents least-privilege tools, validate
arguments and outputs in code, require approval for side effects, and fail closed. Assume
every dependency fails: bound it, degrade, and tell the user what's missing.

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
