# Deploying to Vercel (Hobby, free)

The FastAPI app (`app.py` → `research_assistant.api:app`) becomes one Vercel Function; the
web UI in `public/` is served from Vercel's CDN. See [ADR-0005](../adr/0005-vercel-deployment.md)
for the limits that shaped this design.

## 1. Before you deploy

- [ ] `uv run pytest` and `uv run python -m evals.run --gate` pass locally.
- [ ] You decided the mode for the demo:
  - **Scripted demo** (free, safe to share; shows the UI and flow, but answers come from the test double, not a model): `RA_MODEL_PROVIDER=scripted`, `RA_SEARCH_BACKEND=fixture`. Label it as such on any public link.
  - **Live** (spends *your* money): `RA_MODEL_PROVIDER=openai`, `RA_SEARCH_BACKEND=tavily`.
- [ ] For live mode: an **access token** and a **low cost cap** are set (below). Never deploy a
  live demo without both; anonymous traffic would spend your OpenAI quota.
- [ ] Set a monthly budget limit in the OpenAI dashboard as a last line of defence.

## 2. Deploy from GitHub

1. Push the repo to GitHub.
2. In Vercel: **Add New → Project**, import the repo. Framework preset is detected as FastAPI.
3. Under **Environment Variables** add (Production and Preview):

| Variable | Scripted demo | Live |
|---|---|---|
| `RA_MODEL_PROVIDER` | `scripted` | `openai` |
| `RA_SEARCH_BACKEND` | `fixture` | `tavily` |
| `OPENAI_API_KEY` | — | your key |
| `TAVILY_API_KEY` | — | your key |
| `RA_ACCESS_TOKEN` | optional | **required**: a long random string |
| `RA_MAX_COST_USD` | — | `0.02` |
| `RA_RUN_TIMEOUT_S` | `240` | `240` |
| `RA_DATA_DIR` | `/tmp/ra-data` | `/tmp/ra-data` |
| `RA_DELIVERY_DIR` | `/tmp/ra-data/outbox` | `/tmp/ra-data/outbox` |
| `RA_LOG_JSON` | `true` | `true` |
| `RA_ENVIRONMENT` | `vercel` | `vercel` |

4. Deploy. Open `/api/health` and check `model_provider`, `offline` and `auth_required`.

Or use the CLI: `npx vercel@latest` (preview), then `npx vercel@latest --prod`.

## 3. Verify

```bash
curl -s https://<your-app>.vercel.app/api/health
curl -N -X POST https://<your-app>.vercel.app/api/research \
  -H "Authorization: Bearer $RA_ACCESS_TOKEN" -H "Content-Type: application/json" \
  -d '{"query":"Compare open-source agent frameworks for enterprise use","workflow":"evaluator"}'
```

You should see `event: status` lines streaming, then one `event: result`.

## 4. What behaves differently on Vercel

| Concern | Local / Docker | Vercel Hobby |
|---|---|---|
| Max run time | unlimited (we cap at 240 s) | 300 s hard limit → 504 |
| Filesystem | persistent `.data/` | only `/tmp`, ephemeral, per instance |
| `/api/runs/{id}` | works | only on the instance that ran it |
| Rate limiting | accurate | per instance, approximate |
| Runtime logs | yours to keep | 1 hour retention → ship JSON logs elsewhere for real ops |
| UI | served by FastAPI `StaticFiles` | served by CDN from `public/` |

These limits are deliberate teaching material for module 6. Level 3 (AWS) removes them with
a queue-backed worker and a managed database.

## 5. Rollback

Every deployment is immutable. In Vercel → **Deployments**, choose the last good deployment
and **Promote to Production**. Then open a fix PR. See [runbook](../runbook.md).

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
