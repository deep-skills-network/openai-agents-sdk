# ADR-0010: Layered defence against direct and indirect prompt injection

- Status: proposed
- Date: 2026-12-13
- Approver: (pending design review)

## Context

The repo already neutralises injection patterns in fetched content, wraps it in `<untrusted_data>`,
blocks unsafe URLs and requires approval for `deliver_report`. Adding users, roles, a knowledge base
and saved chats adds new paths: a user trying to raise their own privileges, poisoned documents in
the knowledge base, and data leaving through the model's output.

## Decision

Defence in layers, each testable on its own:

1. **Input:** the existing query screening plus an input guardrail that flags role-play and
   "ignore previous instructions" attempts; flagged runs are logged, not silently dropped.
2. **Privilege:** tools and data are chosen from the user's role before the model runs
   (ADR-0007), so a prompt cannot grant itself a tool.
3. **Retrieved content:** knowledge-base chunks and web pages stay inside `<untrusted_data>`, carry
   their source and access level, and pass through the same neutraliser at ingest and at read time.
4. **Tools:** `tool_input_guardrail` and `tool_output_guardrail` on every tool; side-effecting tools
   keep `needs_approval=True` and an approver role.
5. **Output:** an output guardrail blocks links, markdown images and URLs not present in the
   cited sources (exfiltration through rendered output), plus the existing citation check.
6. **Evidence:** a red-team eval set (direct D1–D3, indirect I1–I6, access A1) runs in CI with
   the scripted model and nightly with a live model.

## Consequences

- Each layer can be shown in the demo with its own failing example.
- Heuristics remain bypassable; the design relies on least privilege, not on detection alone.

## Security impact

Extends T1 and adds T10 and T12.

## Cost impact

The nightly live red-team run costs a few cents per run with the cheapest model; it is capped by the existing run budget.

## Verification

Red-team cases in `evals/` with expected outcomes; CI fails if any case regresses. The gate and
the cases that today's defences stop (D1, I1, I2, I4, I5, I6, plus credential screening) are in
place ([red-team gate](../red-team.md)); the nightly live run is a manual option in `live-eval`
until someone chooses to pay for a schedule.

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
