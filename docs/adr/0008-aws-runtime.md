# ADR-0008: AWS runtime on Lambda behind CloudFront

- Status: proposed
- Date: 2026-12-13
- Approver: (pending design review)
- Supersedes (when accepted): the production half of [ADR-0005](0005-vercel-deployment.md); Vercel stays for the free public demo.

## Context

The course needs a repeatable deployment to AWS with Terraform, cheap enough to leave running
for a showcase. AWS App Runner stopped accepting new customers on 30 April 2026, so it is not an option.

## Decision

Level 2 topology, all in one region:

- **UI:** Next.js static export in a private S3 bucket, served by CloudFront with origin access control.
- **API:** the existing FastAPI app as a Lambda container image with the AWS Lambda Web Adapter
  and response streaming, reached through a Lambda function URL that only CloudFront may call.
- **Data:** Neon Postgres with pgvector (ADR-0011). DynamoDB only for rate-limit counters, so the
  limit holds across Lambda instances.
- **Secrets:** SSM Parameter Store SecureString, read at cold start. Nothing secret in environment
  variables or images.
- **Guard rails on cost:** reserved concurrency on the function, AWS Budgets alerts, the existing per-run caps.

Level 3 moves the API to ECS Fargate behind an ALB when runs exceed Lambda's 15-minute limit or
need a queue and worker.

### Open question (step 6)

CloudFront origin access control on a function URL replaces the viewer's `Authorization` header
and needs a client-side body hash, so the Clerk token cannot travel as a Bearer header through it.
The choice between keeping origin access control (token in its own header) and a secret origin
header checked by the app is recorded in [deploying to AWS](../deployment/aws.md#open-design-question-blocks-6b).

## Consequences

- Near-zero cost when idle; cold starts of a few seconds on the first request.
- Lambda's 15-minute ceiling caps run length; the run timeout stays well below it.
- One more cloud account to secure; ADR-0009 covers how CI reaches it.

## Security impact

Adds threat-model row T13 (CI/CD and cloud credential compromise). Network egress controls for
`read_page` (T3) become possible with a VPC and NAT, but that costs money, so it is listed as a
Level 3 option.

## Cost impact

Within the AWS free tier at demo traffic except CloudFront data out beyond the free allowance and
any NAT gateway (not used at Level 2). Budgets alert at $5 and $20.

## Verification

`terraform plan` in CI shows no drift; a smoke test after each deploy calls `/healthz` and runs one
scripted research request through CloudFront.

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
