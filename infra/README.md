# infra/

Here today:

- `db/001_knowledge.sql`: the knowledge base table, row-level security policies and the `ra_app`
  role ([knowledge base](../docs/knowledge-base.md)). Run it as the database owner; safe to re-run.
- `db/002_chats.sql`: saved chats per user, with row-level security
  ([saved chats](../docs/saved-chats.md)). Run it after 001, as the owner; safe to re-run.
- `terraform/bootstrap/`: run once by a human admin. Terraform state bucket, GitHub OIDC roles
  (plan, staging, production), image registry and budget alerts
  ([deploying to AWS](../docs/deployment/aws.md)). Checked on every pull request by the
  `terraform` workflow (fmt, validate, tflint, Checkov).

Layout (step 6 fills in `envs/` and `modules/` next):

```
infra/
├── db/            SQL applied to Postgres (Neon), in order
└── terraform/
    ├── bootstrap/ state bucket, OIDC roles, ECR, budgets (local state, run once)
    ├── modules/   ui (S3 + CloudFront), api (Lambda), rate-limit table
    └── envs/      staging, production (S3 state with use_lockfile)
```

Principles: OpenTofu/Terraform, remote state, OIDC from GitHub Actions (no static keys),
least-privilege IAM, everything tagged with cost-allocation tags. See [../docs/roadmap.md](../docs/roadmap.md).

---

<!-- skillup-branding:start -->
## About the mentor

**Sanjay Negi** brings 23+ years of industry experience and helps experienced software engineers and technology leaders transition into high-value AI roles, including **AI Engineer**, **Forward Deployed Engineer**, and **GenAI Architect**. He has trained more than 1,100 experienced engineers.

<p align="center">
  <img src="../docs/assets/SkillUpWithSanjay.png" alt="#SkillUpWithSanjay logo" width="60">
</p>

<p align="center">
  <strong>#SkillUpWithSanjay</strong><br>
  <a href="https://www.sanjaynegi.in" target="_blank" rel="noopener noreferrer">Website</a>
  &nbsp;&middot;&nbsp;
  <a href="https://www.linkedin.com/in/sanjay-negi-ai/" target="_blank" rel="noopener noreferrer">LinkedIn</a>
</p>
<!-- skillup-branding:end -->
