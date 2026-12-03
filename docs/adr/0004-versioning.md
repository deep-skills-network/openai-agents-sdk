# ADR-0004: Version everything that changes behaviour

- Status: accepted
- Date: 2026-12-03

## Decision

| Artifact | How it is versioned |
|---|---|
| Code, schemas, tool contracts | Git + semantic version in `pyproject.toml` |
| Agent instructions | `PROMPT_VERSION` in `prompts.py`, recorded on every run, trace and eval report |
| Model | `RA_OPENAI_MODEL` pinned explicitly; never an alias that can move under you |
| Dependencies | `uv.lock` committed; CI installs with `--locked` |
| Eval datasets and thresholds | In Git under `evals/`; held-out set never used for tuning |
| Deployment config | `vercel.json`, `Dockerfile`, environment variables in the platform |

## Consequences

When quality or cost changes, you can answer "what changed?" from the run record alone.
Any prompt edit must bump `PROMPT_VERSION` and pass the eval gate.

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
