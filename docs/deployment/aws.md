# Deploying to AWS (step 6)

Step 6 moves the app from Vercel to AWS with Terraform and GitHub Actions, as decided in
[ADR-0008](../adr/0008-aws-runtime.md) (runtime) and [ADR-0009](../adr/0009-cicd-and-promotion.md)
(pipeline). It lands in small pull requests:

| Part | What it adds | Status |
|---|---|---|
| **6a** | `infra/terraform/bootstrap`: state bucket, GitHub OIDC roles, image registry, budget alerts. CI static checks for all Terraform. | this PR |
| 6b | `infra/terraform/envs/{staging,production}`: UI bucket + CloudFront, the API on Lambda, rate-limit table. | next |
| 6c | `deploy.yml`: build once, deploy to staging, smoke + eval gates, approved promotion to production. | after 6b |

Nothing here runs against AWS until you do the one-time setup below. The CI checks in 6a need no
AWS account at all.

## What the bootstrap creates

| Resource | Why |
|---|---|
| S3 bucket `ra-tfstate-<account>-<region>` | Terraform state for staging and production. Versioned, KMS-encrypted, no public access, TLS only. Locks with `use_lockfile` (no DynamoDB table). |
| KMS key `alias/ra-infra` | Encrypts the state and the images. Rotates yearly. |
| GitHub OIDC provider | Lets GitHub Actions get short-lived AWS credentials. No access keys exist anywhere. |
| Role `ra-gha-plan` | Assumable only by **pull request** runs of this repo. Read-only, plus writing the state lock. |
| Role `ra-gha-staging` | Assumable only by runs in the GitHub environment **staging**. Changes only `ra-staging-*` resources and the `envs/staging/` state. Pushes images. |
| Role `ra-gha-production` | Assumable only by runs in the GitHub environment **production**, which you approve. Changes only `ra-production-*` resources. Cannot push images: it deploys what staging tested. |
| Policies `ra-<env>-boundary` | A permissions boundary. Every role a deploy creates (such as the Lambda's) must carry it, so a deploy can never mint a stronger role or reach the other environment. |
| ECR repository `ra-api` | Container images. Tags are immutable and scanned on push; the 20 newest are kept. |
| Budget `ra-monthly` | Emails you at $5 (25%), at $20 (100%) and when the forecast passes $20. |

### Who can do what

```
pull request run  ──► ra-gha-plan         read everything, write only *.tflock
push to main      ──► ra-gha-staging      ra-staging-* only, must attach the staging boundary
you approve       ──► ra-gha-production   ra-production-* only, pull images, no push
anything else     ──► nothing             (a branch run or a fork cannot assume any role)
```

Two known gaps, both fixed in step 8 (run-time hardening): CloudFront does not support naming
distributions in IAM, so either deploy role could change the other environment's distribution;
and the plan role's `ReadOnlyAccess` can read object contents in the project's buckets.

## One-time setup (yours)

### 1. AWS account

1. Sign up at aws.amazon.com and choose the **Free** plan. AWS's free plan page says new accounts
   get up to $200 in credits ($100 at sign-up, up to $100 more for trying services) and the plan
   lasts up to 6 months or until the credits run out. At the end the account is **suspended**
   unless you upgrade to the Paid plan; data is kept 90 days and then erased
   ([AWS Free Tier FAQs](https://aws.amazon.com/free/faqs/)).
2. Turn on **MFA for the root user** and stop using root.
3. In **IAM Identity Center** (free), create a user for yourself with the `AdministratorAccess`
   permission set. This is the only human admin; GitHub never gets it.

### 2. Your laptop

- AWS CLI v2 and Terraform 1.10 or later (`terraform -version`).
- Sign in: `aws configure sso --profile ra-admin` (region `ap-south-1`), then
  `aws sso login --profile ra-admin` and check with `aws sts get-caller-identity --profile ra-admin`.

### 3. Run the bootstrap once

```bash
cd infra/terraform/bootstrap
cp terraform.tfvars.example terraform.tfvars   # put your email in budget_email
export AWS_PROFILE=ra-admin
terraform init
terraform plan -out bootstrap.tfplan            # read it: 24 resources
terraform apply bootstrap.tfplan
terraform output
```

- Confirm the subscription mail AWS Budgets sends you, or no alert will arrive.
- The bootstrap's own state stays in `terraform.tfstate` in that folder (git-ignored). It holds no
  secrets, but keep a private copy: without it, changing the bootstrap means importing resources.

### 4. Wire up GitHub

In the repository's **Settings**:

1. **Environments → New environment** `staging`: deployment branches **Selected branches → main**.
2. **Environments → New environment** `production`: deployment branches **main**, **Required
   reviewers**: you, and tick **Prevent self-review** only if a second reviewer exists.
3. **Secrets and variables → Actions → Variables** (repository):
   `AWS_REGION`, `TF_STATE_BUCKET`, `AWS_PLAN_ROLE_ARN` from `terraform output`.
4. In each environment, the variable `AWS_DEPLOY_ROLE_ARN` from `aws_deploy_role_arn`.

These are variables, not secrets: a role ARN is useless without the OIDC trust that only this
repository's runs satisfy.

### 5. App secrets in Parameter Store

The app reads these at cold start; they are never in Terraform, images or GitHub.

| Parameter (per environment) | Value |
|---|---|
| `/ra/<env>/OPENAI_API_KEY` | OpenAI key (live mode only) |
| `/ra/<env>/TAVILY_API_KEY` | Tavily key (live mode only) |
| `/ra/<env>/RA_DATABASE_URL` | Neon connection string for the `ra_app` role, not the owner |

Type the value at a hidden prompt so it stays out of your shell history:

```bash
read -rs VALUE && aws ssm put-parameter --profile ra-admin --region ap-south-1 \
  --name /ra/staging/OPENAI_API_KEY --type SecureString --value "$VALUE" && unset VALUE
```

The Clerk JWT key is a public key, so it goes in as plain configuration in step 6b.

## How to check 6a

No AWS needed:

1. Open the pull request: the **terraform** workflow runs `terraform fmt`, `terraform validate`,
   `tflint` and Checkov on every stack under `infra/terraform`.
2. Locally (optional): `pipx run checkov -d infra/terraform --framework terraform --compact`
   should report 0 failed checks. Every skipped check carries its reason in a
   `#checkov:skip=` comment next to the resource.

### See it fail

In `bootstrap/state.tf` set `block_public_acls = false`, and in `bootstrap/ecr.tf` set
`image_tag_mutability = "MUTABLE"`. Checkov fails three checks (CKV_AWS_53, CKV2_AWS_6,
CKV_AWS_51) and the pull request goes red. Undo both.

With an AWS account: run a workflow on a branch that tries
`aws-actions/configure-aws-credentials` with the production role. STS refuses it with
`Not authorized to perform sts:AssumeRoleWithWebIdentity`, because the token's `sub` is
`repo:deep-skills-network/openai-agents-sdk:ref:refs/heads/<branch>`, not
`...:environment:production`.

## Open design question (blocks 6b)

ADR-0008 says the API is "a Lambda function URL that only CloudFront may call". CloudFront's
origin access control does that by signing each request with SigV4, which **replaces the
`Authorization` header** that carries the Clerk token, and it requires the client to send a
SHA-256 hash of every POST body (`x-amz-content-sha256`)
([CloudFront developer guide](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-restricting-access-to-lambda.html)).
Two ways forward:

1. **AWS signing:** keep origin access control. The Clerk token moves to its own header and the
   web client sends the body hash. AWS refuses every caller but CloudFront.
2. **Secret header:** a function URL open to the internet, with CloudFront adding a secret header
   that app middleware checks. Callers are unchanged; the guard lives in our code.

Recommended: option 1. Pending the maintainer's decision.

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
