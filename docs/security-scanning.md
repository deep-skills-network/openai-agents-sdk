# Security scanning

Four scans run in `.github/workflows/security.yml` on every pull request, on pushes to `main`,
and every Monday (a new CVE can appear in code nobody changed). All of them are free for a public
repository. This implements the scanning part of [ADR-0009](adr/0009-cicd-and-promotion.md) and
covers threat-model rows T8 and T13.

| Job | Tool | What it catches | Fails the check when |
|---|---|---|---|
| `codeql (python)` | GitHub CodeQL, `security-extended` queries | Injection, unsafe deserialisation, SSRF-shaped data flows, weak crypto in our code | Results appear in the Security tab; the check itself fails only on analysis errors |
| `codeql (actions)` | GitHub CodeQL for workflow files | Script injection through `${{ }}`, over-broad tokens, untrusted checkouts in workflows | As above |
| `pip-audit` | [pip-audit](https://pypi.org/project/pip-audit/) 2.10.1 against the PyPI advisory database | Known vulnerabilities in the exact versions in `uv.lock` | Any known vulnerability, or a package it can't audit |
| `gitleaks` | [gitleaks](https://github.com/gitleaks/gitleaks) 8.30.1, open-source CLI | API keys, tokens and private keys anywhere in the git history | Any finding not on the allowlist in `.gitleaks.toml` |
| `image scan (grype)` | [Grype](https://github.com/anchore/grype) 0.122.1 on the built Docker image | Known vulnerabilities in OS packages and Python packages inside the image | A high or critical finding that has a fix available |

Dependabot (`.github/dependabot.yml`) opens weekly update PRs for `uv.lock`, the GitHub Actions
SHA pins and the Docker base images, so a failing scan usually has a ready fix.

## Pinning, and why it matters here

Every third-party action in this repo is pinned to a full commit SHA, with the version in a
comment. Binaries the workflow downloads are checked against a SHA-256 written in the workflow.

In March 2026 an attacker force-pushed most of the version tags of `aquasecurity/trivy-action`
and all tags of `aquasecurity/setup-trivy` to malicious commits, and published a malicious Trivy
release. Every workflow that used those actions by tag ran code that stole the runner's secrets
([Aqua's write-up](https://www.aquasec.com/blog/trivy-supply-chain-attack-what-you-need-to-know/),
[advisory GHSA-69fq-xp46-6x23](https://github.com/aquasecurity/trivy/security/advisories/GHSA-69fq-xp46-6x23)).
A SHA pin would not have changed. That is why the image scan here uses Grype with a verified
checksum, and why Dependabot, not a moving tag, decides when a pin changes.

## Fake keys in tests

The tests, evals and the M05 lab contain deliberately fake keys (for example
`sk-abcdefghijklmnopqrstuvwx`) to prove that query screening rejects them. `.gitleaks.toml`
allowlists them by their alphabet-run pattern, not by file path, so a real key added to the same
files is still caught.

## When a scan fails

1. **pip-audit:** read the advisory. If a fixed version exists, run `uv lock --upgrade-package <name>`
   and commit the new `uv.lock`. If none exists and the code path isn't reachable, record the
   decision in the threat model and add `--ignore-vuln <id>` to the workflow with a comment and a
   review date.
2. **gitleaks:** treat any real key as leaked: revoke it at the provider first, then remove it. Deleting
   the commit does not make it safe. Only add an allowlist entry for a value that is provably fake.
3. **Grype:** the runtime stage of the `Dockerfile` runs `apt-get upgrade`, so a rebuild picks up Debian security fixes. If a finding remains, move to a newer base image (Dependabot usually has the PR ready). If the finding is
   in a Python package, fix it in `uv.lock` as for pip-audit.
4. **CodeQL:** fix the code, or dismiss the alert in the Security tab with a reason a reviewer can check.

## Repository settings that complete this (not set by code)

These are switches in Settings, Code security, and are off until a maintainer turns them on:

- Secret scanning with push protection (blocks a push that contains a known key format).
- Dependabot alerts and Dependabot security updates.
- Private vulnerability reporting (used by [SECURITY.md](../SECURITY.md)).
- Required status checks on `main`, once the ruleset is on (see [design review](design-review.md)).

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
