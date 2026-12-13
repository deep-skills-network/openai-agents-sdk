# Design review

Any change that alters who can do what, what the agents can reach, or how the system is deployed
gets a design review before code merges. The review is light: a short ADR and this checklist,
approved by a code owner.

## When a review is needed

The `design-review` check fails a pull request that changes any of these paths without also
changing `docs/adr/` or `docs/threat-model.md`, unless a maintainer adds the `design-approved` label:

- `src/research_assistant/guardrails.py`, `src/research_assistant/tools/`,
  `src/research_assistant/api.py`, `src/research_assistant/context.py`
- `policy/`, `infra/`, `.github/workflows/`, `Dockerfile`

The label is for changes that touch those paths without changing the design, such as a typo or a
dependency bump. Whoever adds it says why in a pull request comment.

## Checklist

Copy this into the ADR or the pull request description and answer each line.

- [ ] **Data flows:** what data enters, where it is stored, who can read it, how long it is kept.
- [ ] **Trust boundaries:** which inputs are untrusted (users, web pages, documents, tool output) and where they are checked.
- [ ] **Identity and permissions:** which roles can use the change, enforced at which layer (API, agent build, tool).
- [ ] **Tools:** any new tool or data source, its side effects, and whether it needs approval.
- [ ] **Prompt injection:** how direct and indirect injection is handled, and which red-team case
  proves it (add it to the [red-team gate](red-team.md) if none does).
- [ ] **Failure modes:** timeouts, retries, partial results, and what the user sees.
- [ ] **Cost ceiling:** the worst-case spend per run and per day, and what enforces it.
- [ ] **Observability:** the traces, metrics or logs that show it working in production.
- [ ] **Rollback:** how to turn it off or revert without data loss.
- [ ] **Threat model:** rows added or changed in [threat-model.md](threat-model.md).

## How the gates fit together

| Gate | Where | Blocks |
|---|---|---|
| ADR with status `proposed` | `docs/adr/` | Nothing on its own; it is the thing reviewers approve |
| Code owner review | `.github/CODEOWNERS` + repository ruleset | Merging sensitive paths without the owner's approval |
| `design-review` check | `.github/workflows/design-review.yml` | Sensitive changes with no ADR, threat-model update or label |
| `ci` checks | `.github/workflows/ci.yml` | Lint, type, test or eval regressions |
| Production approval | GitHub `production` environment | Deploying without a named reviewer (planned, ADR-0009) |

An ADR moves from `proposed` to `accepted` in the pull request that implements it, after the code
owner approves. Superseded ADRs stay in the folder with a pointer to their replacement.

## Proposed for Level 2

| ADR | Decision |
|---|---|
| [0006](adr/0006-clerk-identity.md) | Clerk for identity, the backend for every decision |
| [0007](adr/0007-rbac-policy.md) | Role-based access control in a reviewed policy file |
| [0008](adr/0008-aws-runtime.md) | AWS runtime on Lambda behind CloudFront |
| [0009](adr/0009-cicd-and-promotion.md) | CI/CD with GitHub Actions, Terraform and gated environments |
| [0010](adr/0010-prompt-injection-defence.md) | Layered defence against direct and indirect prompt injection |
| [0011](adr/0011-data-layer-pgvector.md) | Postgres with pgvector, row-level security and saved chats |

---

<!-- skillup-branding:start -->
## About the mentor

**Sanjay Negi** brings 23+ years of industry experience and helps experienced software engineers and technology leaders transition into high-value AI roles, including **AI Engineer**, **Forward Deployed Engineer**, and **GenAI Architect**. He has trained more than 1,100 experienced engineers.

<p align="center">
  <img src="assets/SkillUpWithSanjay.png" alt="#SkillUpWithSanjay logo" width="60">
</p>

<p align="center">
  <strong>#SkillUpWithSanjay</strong><br>
  <a href="https://www.sanjaynegi.in" target="_blank" rel="noopener noreferrer">Website</a>
  &nbsp;&middot;&nbsp;
  <a href="https://www.linkedin.com/in/sanjay-negi-ai/" target="_blank" rel="noopener noreferrer">LinkedIn</a>
</p>
<!-- skillup-branding:end -->
