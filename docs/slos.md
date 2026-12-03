# SLIs and SLOs (teaching targets)

These are **illustrative targets to calibrate**, not measured guarantees. Measure first,
then set targets with your stakeholders.

| SLI | How it is measured | Example SLO |
|---|---|---|
| Run success rate | `status in (succeeded, degraded)` / runs, excluding `rejected` | ≥ 98% over 7 days |
| Degraded rate | `status == degraded` / runs | ≤ 10% (an alert, not a failure) |
| p95 run latency | `metrics.duration_s` | < 90 s for `evaluator` with live APIs |
| Grounding | eval `grounded` check on sampled runs | 100% (any failure is a P1 bug) |
| Quality | LLM judge pass rate on sampled runs, calibrated vs humans | ≥ 85% |
| Cost per run | `metrics.cost_usd` | p95 ≤ $0.02 |
| Injection flags | runs with `guardrail_trips` containing injection | tracked; spikes trigger review |
| Empty-result rate, per source | `metrics.source_stats[src].empty` / `.searches` | alert on a jump vs the 7-day baseline |
| Evidence per run, per source | `metrics.source_stats[src].evidence` | alert when a source's median drops to 0 |
| Contract violations | `metrics.contract_violations` | 0; any occurrence pages the owner of that adapter |

### Why the per-source rows exist

Search providers fail silently. An API that renames a field, changes ranking or starts
returning nothing still answers HTTP 200, and the run still "succeeds" on the remaining
sources. The success rate stays green while answer quality quietly drops. Three layers catch
this, from fastest to slowest:

1. **Response contracts** (`tools/contracts.py`): a changed shape raises a "response contract
   violation" on the first request instead of becoming an empty list.
2. **Per-source signals** (this table): a provider whose empty-result rate jumps, or whose
   evidence count falls to zero, is visible on a dashboard before anyone files a complaint.
3. **Scheduled drift check** (`.github/workflows/tool-drift.yml`, `evals/drift.py`): weekly,
   compares live results with what the cassettes recorded. See
   [testing-modes.md](testing-modes.md#what-replay-does-not-cover-tool-drift).

## Where the numbers come from

Every run logs one `run.finished` event with all metrics (JSON when `RA_LOG_JSON=true`).
Ship those logs to any log store and compute the SLIs there. Module 7 builds this from the
local run store as a starting point.

## Error budget policy (example)

If the 7-day success rate falls below the SLO, freeze prompt and model changes until a fix
lands and the eval gate passes on the failing cases.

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
