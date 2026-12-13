# ADR-0011: Postgres with pgvector, row-level security and saved chats

- Status: proposed
- Date: 2026-12-13
- Approver: (pending design review)

## Context

We need per-user chat history, a knowledge base that different roles see differently, and
retrieval that cannot leak a document to someone who may not read it. Run state today is
in-memory or file based.

## Decision

- **Store:** Postgres with the pgvector extension, hosted on Neon's free plan (scale to zero).
  Qdrant with payload filters stays a documented alternative.
- **Documents:** each chunk carries `tenant_id`, `access_level` (0 public, 1 internal,
  2 confidential), `allowed_roles`, `owner_id`, `source` and `ingested_at`.
- **Isolation:** row-level security on every table. Each request runs in a transaction that sets
  `app.tenant_id`, `app.user_id`, `app.clearance` and `app.roles` with `SET LOCAL`; policies compare
  rows against those values. The application role is not the table owner, so policies always apply.
- **Retrieval:** filters are applied in the same SQL as the vector search (pre-filtering), with
  pgvector iterative index scans so filtered queries still return enough results.
- **Chats:** the Agents SDK `SQLAlchemySession` (`openai-agents[sqlalchemy]` with `asyncpg`) keyed
  by `user_id` and conversation id, plus a `conversations` table for titles and soft delete.

## Consequences

- One database for documents, vectors, chats and audit rows keeps the demo simple.
- Neon cold starts add latency to the first query after idle.
- Free-plan limits (storage and compute hours) cap the size of the demo knowledge base.

## Security impact

Adds T11 (cross-tenant or cross-level retrieval leakage). Closes the residual risk in T7.

## Cost impact

Free on Neon's free plan at course scale. A paid plan is needed only for always-on compute or more storage.

## Verification

Tests that run the same query as each role and assert which document ids come back, and a test
that a missing `SET LOCAL` returns nothing rather than everything.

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
