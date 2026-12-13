# Knowledge base fixtures

Seed documents for the knowledge base (`src/research_assistant/knowledge.py`, ADR-0011). The
in-memory store loads them at start-up; `research-assistant kb seed` writes them to Postgres.

Each file is Markdown with YAML front matter:

```yaml
---
title: Release approval checklist
access_level: internal        # public | internal | confidential (policy/rbac.yaml)
allowed_roles: [approver]     # optional; empty means any role at or above the level
tenant_id: default            # optional; a Clerk organization id, "default" for no org
---
```

The file name (without `.md`) is the document id. Every document here is made up for the
course; none of it is real company data.

| Document | Level | Roles | Tenant | Who can read it |
|---|---|---|---|---|
| `agent-frameworks-primer` | public | any | default | everyone |
| `prompt-injection-basics` | public | any | default | everyone |
| `pgvector-filtering` | public | any | default | everyone |
| `eval-results-q4` | internal | any | default | analyst, approver, admin |
| `release-approval-checklist` | internal | approver | default | approver, admin |
| `vendor-pricing-contract` | confidential | any | default | admin |
| `incident-review-nov-2026` | confidential | any | default | admin |
| `acme-onboarding` | public | any | org_acme | members of the `org_acme` organization only |

---

<!-- skillup-branding:start -->
## About the mentor

**Sanjay Negi** brings 23+ years of industry experience and helps experienced software engineers and technology leaders transition into high-value AI roles, including **AI Engineer**, **Forward Deployed Engineer**, and **GenAI Architect**. He has trained more than 1,100 experienced engineers.

<p align="center">
  <img src="../../../../docs/assets/SkillUpWithSanjay.png" alt="#SkillUpWithSanjay logo" width="60">
</p>

<p align="center">
  <strong>#SkillUpWithSanjay</strong><br>
  <a href="https://www.sanjaynegi.in" target="_blank" rel="noopener noreferrer">Website</a>
  &nbsp;&middot;&nbsp;
  <a href="https://www.linkedin.com/in/sanjay-negi-ai/" target="_blank" rel="noopener noreferrer">LinkedIn</a>
</p>
<!-- skillup-branding:end -->
