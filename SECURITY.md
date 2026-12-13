# Security policy

This repository is a teaching reference for production-grade agent systems. It is not a hosted
service with users' data, but the deployed demo does hold API keys and a budget, so reports are welcome.

## Reporting a vulnerability

Please report privately through GitHub: open the repository's **Security** tab and choose
**Report a vulnerability**. Do not open a public issue for anything that could be exploited.

Helpful details: what you found, the steps to reproduce it, and what an attacker could do with it.
Prompt-injection findings are in scope when they cross a boundary described in
[the threat model](docs/threat-model.md), for example reaching a tool or data the user's role should not reach.

## Automated checks

Every pull request runs CodeQL, `pip-audit`, gitleaks and an image scan. See
[docs/security-scanning.md](docs/security-scanning.md). It also runs a red-team gate of known
prompt-injection, credential and SSRF attacks, which fails if any of them gets through. See
[docs/red-team.md](docs/red-team.md). Sign-in and role checks have their own tests, including a
role-by-route matrix generated from `policy/rbac.yaml`. See [docs/auth-rbac.md](docs/auth-rbac.md).

## What to expect

- An acknowledgement within 7 days.
- A fix or a documented decision, with credit if you want it, once the issue is confirmed.

## Supported versions

Only the `main` branch is supported.

---

<!-- skillup-branding:start -->
## About the mentor

**Sanjay Negi** brings 23+ years of industry experience and helps experienced software engineers and technology leaders transition into high-value AI roles, including **AI Engineer**, **Forward Deployed Engineer**, and **GenAI Architect**. He has trained more than 1,100 experienced engineers.

<p align="center">
  <img src="docs/assets/SkillUpWithSanjay.png" alt="#SkillUpWithSanjay logo" width="60">
</p>

<p align="center">
  <strong>#SkillUpWithSanjay</strong><br>
  <a href="https://www.sanjaynegi.in" target="_blank" rel="noopener noreferrer">Website</a>
  &nbsp;&middot;&nbsp;
  <a href="https://www.linkedin.com/in/sanjay-negi-ai/" target="_blank" rel="noopener noreferrer">LinkedIn</a>
</p>
<!-- skillup-branding:end -->
