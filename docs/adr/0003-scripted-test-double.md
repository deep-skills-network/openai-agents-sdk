# ADR-0003: Three ways to run the same code: live, replayed, scripted

- Status: accepted (revised 2026-12-03)
- Date: 2026-12-03

## Context

An agent system wraps a paid, non-deterministic dependency. You can't gate every pull request
on live model calls: they're slow, they vary run to run, and you can't make a real model fail
on cue. But a course, or a team, that never looks at real model behaviour isn't doing AI
engineering. Mocking at the HTTP level bypasses the SDK's agent loop, so it doesn't test what
you ship.

## Decision

Every model sits behind `ModelFactory`, and every search source behind `SearchProvider`.
The same code runs in three modes:

| Mode | `RA_MODEL_PROVIDER` | What answers | Use it for |
|---|---|---|---|
| **Live** | `openai` or `ollama` | a real model and real APIs | learning model behaviour, live evals, demos, production |
| **Replay** | `replay` + `RA_CASSETTE` | a cassette recorded from a live run | deterministic regression gates on *real* model behaviour |
| **Scripted** | `scripted` | a deterministic test double implementing the SDK `Model` interface | unit/integration tests, fault injection, first run with no key |

In every mode the real `Runner`, tools, guardrails, structured-output parsing and tracing run
unchanged; only what answers the model call differs.

Cassettes follow the VCR pattern (`llm/cassette.py`): record once with
`--record`, replay forever with `--replay`. Requests are keyed by content, recording and replay
run sequentially so request order is reproducible, and an unrecorded request raises
`CassetteMissError` rather than quietly calling a paid API.

## Consequences

- CI gates every PR on the scripted suite (behaviour of the plumbing, fault paths) and on any
  committed cassettes (behaviour of real models, frozen). The bounded live eval runs before
  releases.
- Scripted results measure **behaviour and plumbing**, never answer quality. The scripted
  writer deliberately under-follows structure on first drafts and obeys injected text when
  the security rule is missing from its prompt; these are regression fixtures, not claims
  about how models behave. Labs say so wherever they appear.
- Any change to prompts, tool descriptions or parameter schemas, output schemas, model settings
  or the model changes cassette keys. A miss means "re-record and review the diff", which
  makes behaviour changes visible in code review.
- Cassettes freeze the outside world. Search-provider drift after recording is out of replay's
  reach; it is covered by strict response contracts, per-source run metrics and a weekly
  live drift check (`evals/drift.py`), none of which call a model.
- Scripted behaviour must track prompts and schemas; CI catches drift.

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
