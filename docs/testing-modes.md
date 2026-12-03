# Live, replay and scripted modes

The same application code runs against three kinds of "model". Pick the one that answers
your question. Design rationale: [ADR-0003](adr/0003-scripted-test-double.md).

| Question you're asking | Mode | Command |
|---|---|---|
| How does a real model behave on this? | **Live** | `RA_MODEL_PROVIDER=openai` (or `ollama`) |
| Did my change alter behaviour we already accepted? | **Replay** | `uv run python -m evals.run --replay cassettes/<file>.json --gate` |
| Does the plumbing work, including every failure path? | **Scripted** | `uv run pytest`, `uv run python -m evals.run --gate` |

## Live

```bash
# .env
RA_MODEL_PROVIDER=openai
OPENAI_API_KEY=sk-...
RA_SEARCH_BACKEND=tavily
TAVILY_API_KEY=tvly-...
RA_MAX_COST_USD=0.03
```

Budgets (`RA_MAX_COST_USD`, `RA_MAX_SEARCHES`, `RA_RUN_TIMEOUT_S`) are enforced in code on
every run. For a free local model use `RA_MODEL_PROVIDER=ollama` and `RA_SEARCH_BACKEND=wikipedia`.

## Recording and replaying cassettes

Record once, with live settings in `.env`:

```bash
uv run python -m evals.run --workflow evaluator --record cassettes/dev-evaluator.json
```

This runs the dev set live, one case at a time, and stores every model and search response.
It costs whatever the live run costs (shown in the report). Review the cassette diff like any
other change, then commit it. From then on, anyone (and CI) can replay it with no keys and no
network:

```bash
uv run python -m evals.run --replay cassettes/dev-evaluator.json --gate
```

What to know:
- **Keys cover everything the model is shown.** A model call's key hashes the instructions, the
  conversation so far (including every tool output), each tool's name, description and
  parameter schema, handoffs, the output JSON schema and the behavioural model settings
  (temperature, tool choice, …; bookkeeping such as `metadata` is excluded). Edit a tool
  docstring, add a parameter, rename an output field or change a setting, and replay fails with
  `CassetteMissError` and tells you to re-record. That's the feature: it turns silent behaviour
  drift into a visible diff in review.
- **Changes in your own tool output are caught too.** If you change how a tool formats its
  results, the next model call's input changes, so its key changes and replay misses.
- **Order is reproducible** because recording and replay run research and tool calls
  sequentially (`Settings.effective_concurrency`). Live runs keep full concurrency.
- **Cost in replay** is reported at the recorded model's price, so a replay report shows what the
  run cost live. Latency in replay is meaningless and isn't gated.
- **Scripted-only cases** (model-level faults such as `writer:fabricate`) are skipped outside
  scripted mode, because you can't make a real model fabricate on cue.
- **Never record secrets or user data.** Record from the eval set, not production traffic, unless
  you redact first.
- **Cassettes age.** CI warns when a cassette is older than 30 days
  (`uv run python -m evals.drift --staleness-only`).

## What replay does not cover: tool drift

A cassette freezes the outside world at recording time. Replay proves *your* code still behaves
the same against those recorded search results; it cannot notice that a provider has since
changed. Two kinds of change matter:

| Drift | Example | Caught by | Result |
|---|---|---|---|
| **Shape** | Tavily renames `content` to `snippet` | response contracts in every adapter (`tools/contracts.py`) and the weekly drift check | `ToolError` "response contract violation", failed source, job fails |
| **Content** | same query now returns different pages | weekly drift check: URL overlap with the recorded results | warning; re-record if behaviour should be re-baselined |

```bash
uv run python -m evals.drift                    # contract probes + a sample of recorded searches
uv run python -m evals.drift --sample 10        # re-run more recorded searches
```

The drift check calls search APIs only, never a model, so it costs no tokens. It runs weekly in
`.github/workflows/tool-drift.yml`. In production, the per-source signals in
[slos.md](slos.md) (empty-result rate, evidence per source, contract violations) catch the same
drift on real traffic.

## Scripted

The scripted test double (`llm/scripted.py`) implements the SDK's `Model` interface with
role-specific, deterministic behaviour. It exists for three jobs:

1. **Tests and CI**: the real agent loop, tools, guardrails and parsing, with no network.
2. **Fault injection**: `--faults writer:fabricate`, `web:inject`, `papers:timeout`, … reproduce
   production failures on demand for break-fix labs.
3. **A first run without keys**, so you can explore the codebase before setting anything up.

It is not a model of model quality. Numbers measured in scripted mode tell you the plumbing
works, never that the product is good.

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
