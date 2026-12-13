# ADR-0009: CI/CD with GitHub Actions, Terraform and gated environments

- Status: proposed
- Date: 2026-12-13
- Approver: (pending design review)

## Context

Today CI runs lint, tests and a Docker build. There is no deployment pipeline, no infrastructure
as code, and no rule that a design change is reviewed before code merges.

## Decision

- **Pull requests:** existing `ci` checks, plus `design-review` (this PR), `terraform fmt/validate`,
  `tflint`, Checkov, `pip-audit`, CodeQL and a `terraform plan` posted as a comment.
- **AWS access:** GitHub OIDC only, no long-lived keys. Three IAM roles:
  - plan role: read-only, trusted for `repo:deep-skills-network/openai-agents-sdk:pull_request`;
  - staging apply role: trusted only for `...:environment:staging`;
  - production apply role: trusted only for `...:environment:production`.
- **Promotion:** merge to `main` builds one image (tagged by commit SHA, pushed to ECR), applies to
  staging, runs smoke and eval gates, then waits for a required reviewer on the `production`
  environment before the same image is applied there.
- **State:** Terraform S3 backend with `use_lockfile = true` (no DynamoDB lock table), versioning and encryption on.
- **Hygiene:** actions pinned to commit SHAs, `permissions` set per job, Dependabot for actions and Python.

## Consequences

- No one deploys from a laptop; the audit trail is in Actions and CloudTrail.
- With a single maintainer, required reviews need either a second reviewer or a documented
  bypass (see the pull request that introduces this ADR).

## Security impact

Mitigates T13 and T8. A compromised workflow can only reach the role for its own trigger and environment.

## Cost impact

GitHub Actions is free for public repositories. ECR storage is a few cents a month with a lifecycle rule.

## Verification

A pull request from a fork cannot assume any role; a run on a branch cannot assume the production
role; production deploys show an approval record.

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
