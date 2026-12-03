# ADR-0001: Coded workflows before autonomous agents

- Status: accepted
- Date: 2026-12-03

## Context

Research could be done by one autonomous agent with tools, or by a coded pipeline of
narrow agents. Autonomy adds flexibility but also variable cost, latency and failure modes
that are hard to test.

## Decision

The product default is the **evaluator-optimizer** workflow: coded routing, planning and
parallel research, plus a bounded LLM review loop. The `single` (augmented LLM) and
`orchestrator` (manager with agents-as-tools) workflows are kept as comparisons.

## Consequences

- Behaviour is predictable and testable stage by stage; budgets are enforced in code.
- Each new degree of autonomy must win on the eval suite (quality at acceptable cost and
  latency) before it ships. Run `uv run python -m evals.run --workflow all`.
- We give up some flexibility on unusual questions; the router's `in_scope` check is the
  escape hatch.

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
