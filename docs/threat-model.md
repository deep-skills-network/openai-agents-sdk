# Threat model (STRIDE-lite)

Assets: the owner's API budget and keys, users' queries, the integrity of reports, the
delivery channel.

| # | Threat | Vector | Mitigation in this repo | Residual risk / next step |
|---|---|---|---|---|
| T1 | Indirect prompt injection | Instructions hidden in search results or fetched pages | Content wrapped in `<untrusted_data>`; injection patterns neutralised and flagged; prompts state the data-not-instructions rule; tools have least privilege; delivery recipient fixed in config; red-team gate cases I1, I5, I6 ([red-team gate](red-team.md)) | Heuristics are bypassable; never give the research agents tools with side effects |
| T2 | Fabricated citations | Model invents sources | Deterministic `citation_problems` + SDK output guardrail; fail closed after one retry; red-team case I2 | Claims can still misrepresent a real source; the LLM judge and human review cover this partially |
| T3 | SSRF | Model asks `read_page` for internal URLs | https only, DNS resolution checked against private/link-local/reserved ranges, no redirects, size cap, tool input guardrail; red-team cases I4 | DNS rebinding between check and connect; enforce egress at the network layer in production |
| T4 | Budget exhaustion (denial of wallet) | Anonymous traffic on a public demo | Access token, per-client rate limit, per-run cost/search/time caps, OpenAI dashboard limit | Rate limit is per instance on serverless; use a shared store or the platform WAF |
| T5 | Credential leakage | Keys pasted in queries, logged or sent to the model | Query screening rejects key-like strings; secrets live in `Settings` (`SecretStr`), never in model-visible context; `trace_include_sensitive_data=false` by default; red-team cases T5 | Logs may still capture queries; apply retention and redaction policies |
| T6 | Unauthorised side effects | Model delivers reports on its own | `deliver_report` has `needs_approval=True`; idempotency key prevents duplicates on retry | Approval UX must show exactly what will be sent |
| T7 | Data leakage across users | Run records or saved chats readable by others; guessing chat ids | Run lookups are scoped to the trusted `user_id` set by the API layer. Saved chats: owner from the verified token only (`chats.owner_for`), random UUID ids, `404` for anything not yours, row-level security on both chat tables with the owner set per transaction, app role checked at start-up ([saved chats](saved-chats.md)) | With sign-in off every caller shares one owner; RLS cannot help if the API builds the owner from the wrong source; no per-user quota yet |
| T8 | Supply chain | Malicious or drifting dependencies, hijacked actions, vulnerable base images | `uv.lock` committed, CI installs `--locked`, small dependency set; `pip-audit`, Grype image scan, CodeQL and gitleaks on every PR and weekly; actions pinned to commit SHAs and downloaded binaries checksum-verified; Dependabot updates ([security scanning](security-scanning.md)) | Scans find known issues only; a malicious new release passes until it is reported. Unfixed OS findings don't block |
| T9 | Token forgery or misuse | Forged, expired or replayed session tokens; tokens issued for another app | RS256-only verification with a pinned key, `exp`/`nbf`/`sub` required, `azp` must be our UI, optional issuer check, size cap; shared token refused in production ([ADR-0006](adr/0006-clerk-identity.md), [sign-in and roles](auth-rbac.md)). The Next.js sign-in screen (`web/`, [sign-in screen](sign-in-ui.md)) keeps the token in memory only and sends it as a Bearer header; CORS allows exactly the authorized parties, with no cookies | Stolen live sessions stay valid until expiry; MFA is a paid Clerk feature |
| T10 | Privilege escalation | Prompts such as "act as admin", edited role claims, calling routes directly | Roles from the verified token only, permissions from `policy/rbac.yaml` only, deny by default, checks at API, agent build and tool call ([ADR-0007](adr/0007-rbac-policy.md), [sign-in and roles](auth-rbac.md)) | Policy drift between `rbac.yaml` and code; covered by the generated role-by-route matrix and the tool drift test |
| T11 | Cross-tenant or cross-level retrieval leakage | Vector search returning chunks above the user's access level or from another tenant | Scope from the verified token only (`knowledge.scope_for`), filter before ranking, row-level security with `set_config(..., true)` per transaction, app role checked at start-up ([ADR-0011](adr/0011-data-layer-pgvector.md), [knowledge base](knowledge-base.md)) | Every user without a Clerk organization shares the `default` tenant; searches are logged (`kb.search`) but there is no audit table yet; the agents' tool takes only a query and is covered by red-team cases F1 to F4; private uploads are visible only to their owner (F5), and admins can list and delete them but not search them; heuristics can miss a cleverly worded injection in a chunk, but it cannot widen the scope |
| T12 | Exfiltration through model output | Injected content makes the model emit links or images carrying user data | Planned ([ADR-0010](adr/0010-prompt-injection-defence.md)): output guardrail allows only URLs from cited sources; UI renders no remote images | New render surfaces (email, markdown export) need the same check |
| T13 | CI/CD and cloud credential compromise | Malicious pull request or action steals deploy credentials | Actions pinned to commit SHAs and workflows scanned by CodeQL ([security scanning](security-scanning.md)). Planned ([ADR-0009](adr/0009-cicd-and-promotion.md)): OIDC roles per trigger and environment, production approval, no long-lived keys | A compromised maintainer account; protect it with 2FA and a second reviewer |

Re-run this table whenever a new tool, data source or integration is added.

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
