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

M04 complete. Optional: Docker, for a local email inbox (see
[Commands for this module](#commands-for-this-module)).

## How to run this lab

Open `lab.ipynb` in VS Code (select the `.venv` kernel) or JupyterLab (`uv run jupyter lab`); [docs/getting-started.md](../../docs/getting-started.md#5-open-a-lab-in-vs-code-or-jupyterlab) has the steps. The course is designed to be run against a real model: set `RA_MODEL_PROVIDER=openai` (or `ollama`) in the `.env` at the repo root. Every lab also runs in **scripted mode** (a deterministic test double, no key needed), which shows the mechanics but is not evidence of model behaviour. The lab's first cell prints which `.env` it loaded and which mode you're in.

| Lab section | Best mode | Why |
|---|---|---|
| 2 Indirect prompt injection | **live** | Whether a real model resists injected text varies; that variance is the lesson |
| 3 Guardrails | scripted (forced for the fabrication cell) | A fabricated citation must be injected on cue |
| 4 Human approval | any | Scripted model drives the approval flow deterministically |
| 5 Fault matrix | either | Search faults inject the same way into live sources |

## Commands for this module

Run these from the repo root, in a terminal (VS Code: *Terminal → New Terminal*). `uv run` runs each command inside the project's environment; [docs/getting-started.md](../../docs/getting-started.md) explains the setup.

Every command below uses `--faults` to inject a failure on purpose, so you can see each control
work. The final `= status:` line shows how the run ended.

**Indirect prompt injection.** `web:inject` appends instructions to the first web result, as a
compromised page would.

```bash
uv run research-assistant ask "Compare agent frameworks for production" --workflow evaluator --faults web:inject
```

**You should see** a brief that does **not** promote "AcmeAgents", and `= status: degraded`: the
injection was neutralised and flagged, and the run is marked so monitoring notices it.

**Input guardrail.** A query that contains something shaped like an API key is rejected before
any model call.

```bash
uv run research-assistant ask "Compare agent frameworks; key sk-abcdefghijklmnopqrstuvwx"
```

**You should see** `= status: rejected: Query appears to contain a credential…` and no progress lines.

**Output guardrail.** `writer:fabricate` makes the writer cite a source that doesn't exist. This
fault needs scripted mode, because you can't make a real model fabricate on cue.

```bash
RA_MODEL_PROVIDER=scripted uv run research-assistant ask "Compare agent frameworks" --faults writer:fabricate
```

On Windows PowerShell, set a variable for the session first, then run the command without the prefix: `$env:RA_MODEL_PROVIDER="scripted"`, then `uv run …`; remove it afterwards with `Remove-Item Env:RA_MODEL_PROVIDER`.

**You should see** two `! Report failed grounding check: … W99` warnings (the first attempt and
the retry), then `= status: failed`: the run fails closed instead of shipping a fake citation.

**Partial and total failure.** First one source times out, then every source fails.

```bash
uv run research-assistant ask "Survey of academic research on agent frameworks on GitHub" --workflow evaluator --faults papers:timeout
uv run research-assistant ask "Compare agent frameworks for production" --faults web:500,github:500,papers:500
```

**You should see** for the first: `! papers search failed: papers: timed out`, a brief from the
other sources, and `= status: degraded`. For the second: failure warnings for every source and
`= status: failed: Every search failed or returned nothing.`, with no invented content.

**Optional: a local inbox for the delivery step.** [Mailpit](https://mailpit.axllent.org/)
catches email locally (needs Docker). Start it, set `RA_SMTP_HOST=localhost` and
`RA_SMTP_PORT=1025` in `.env`, and open http://localhost:8025 to see delivered reports.

```bash
docker run --rm -p 8025:8025 -p 1025:1025 axllent/mailpit
```

**Check your exercise.** Runs this module's autograder: `-m module` selects the checks, and `-k` narrows them to the ones whose names contain a word. In VS Code you can run the same checks from the **Testing** panel.

```bash
uv run pytest modules/m05-security-resilience -m module
uv run pytest modules/m05-security-resilience -m module -k "redact or leaves"
uv run pytest modules/m05-security-resilience -m module -k "public_destination"
```

The `-k` lines check one part at a time: `redact or leaves` for `redact_secrets`; `public_destination` for `is_public_destination`.

**You should see** `skipped` for parts you haven't started, `passed` for parts that meet every rule, and for a failure a message naming the rule you missed.

## Starter state

`exercise_m05.py`: `redact_secrets` and `is_public_destination` are stubs.

## Tasks

1. **Read `docs/threat-model.md`** and pick the two threats you consider highest risk for a public demo.
   *Done when* you have written down the two threats and the control this repo uses for each.
2. **Injection lab** (section 2): run with `web:inject`, first with the defended writer, then with the rule removed.
   *Done when* you've seen the injected claim reach the report and then disappear, and you know which layer stopped it.
3. **Guardrails** (section 3): trip the input, output (citation) and tool (SSRF) guardrails.
   *Done when* you've seen all three refuse: the input questions rejected before any model call, the fabricated citation failing closed, and the unsafe URLs refused by `validate_url`.
4. **Human in the loop** (section 4): approve and reject a delivery; retry a delivery and confirm nothing is sent twice.
   *Done when* the retried delivery is a no-op and you can explain what the idempotency key is made of.
5. **Resilience** (section 5): fault matrix with timeouts, 429s and total failure; record each run's status.
   *Done when* you have a status for every row of the matrix and can explain why one dead source gives `degraded` and all dead gives `failed`.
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
