# Case study M01 · FS-AGT-03 · "Done!" (but it wasn't)

`Format: incident replay · Tier: T3 (silent) · Time: 30–40 min`

## Context

A consulting team uses an early version (v0.3) of this research assistant for weekly
technology briefs. The v0.3 service marked a run `succeeded` whenever the writer returned a
report. Dashboards showed a 100% success rate all month.

## Timeline of complaints (client voice)

- **Week 1** "The briefs on open-source frameworks never mention any GitHub projects any more. Did they all disappear?"
- **Week 2** "One brief said 'no notable open-source implementations exist' for a topic with dozens of popular repos."
- **Week 3** (from the analytics team) "Success rate 100%, latency normal, cost slightly *down*. Can't see a problem."

## Telemetry pack

`run.finished` log events (v0.3, sample)

```json
{"run_id":"7c1e","workflow":"single","status":"succeeded","requests":2,"searches":2,"tool_calls":2,"cost_usd":0.0031,"duration_s":21.4}
{"run_id":"7c22","workflow":"single","status":"succeeded","requests":2,"searches":2,"tool_calls":2,"cost_usd":0.0029,"duration_s":19.8}
```

Trace items for run `7c22` (abridged)

```
tool_call_item         search_web     {"query": "agent frameworks enterprise"}
tool_call_item         search_github  {"query": "agent frameworks"}
tool_call_output_item  search_web     <untrusted_data>[{"id":"W1", ...}, {"id":"W2", ...}]</untrusted_data>
tool_call_output_item  search_github  SEARCH_FAILED (github): HTTP 403. Continue with other sources; do not invent results.
message_output_item    Report         sections: Overview, Findings, "No notable open-source implementations were found."
```

GitHub API response headers captured by a proxy (same week)

```
HTTP/1.1 403
x-ratelimit-limit: 10
x-ratelimit-remaining: 0
x-ratelimit-resource: search
```

## Questions

1. **Scope:** which part of the briefs is wrong, and since when?
2. **Hypotheses:** at least three, across layers (source API, tool contract, model behaviour, status logic).
3. **Isolate:** which span is the first divergence from expected behaviour?
4. **Root cause:** why did a 100%-success dashboard miss it?
5. **Fix:** code changes (more than one is needed).
6. **Prevention:** one eval case and one metric/alert that would catch a recurrence.

Compare your answers with the current code: `tools/function_tools.py::run_search`,
`service.py` (status mapping) and `evals/datasets/dev.jsonl` (partial-failure cases).

> Synthetic scenario based on this repository's real failure paths.

## Reveal

<details>
<summary>Answer the questions above first, then open the reveal</summary>

- **Scope:** GitHub content missing from all briefs since week 1; web content fine.
- **First divergence:** the `search_github` tool output (`SEARCH_FAILED ... HTTP 403`). The model obeyed "do not invent results" but then wrote a misleading negative claim ("no implementations exist") instead of stating a limitation.
- **Root cause:** unauthenticated GitHub search hit its rate limit (10/min search resource) after traffic grew. v0.3 status logic only checked "report returned?", so partial failure was invisible; cost went *down* because fewer tokens were processed (a classic silent-failure tell).
- **Fix:** (1) set `GITHUB_TOKEN` and back off on 403/429 rate-limit responses; (2) count failed sources and mark runs `degraded` (`ctx.failed_sources`, status mapping in `service.py`); (3) writer prompt must state source failures as limitations, never as negative findings.
- **Prevention:** eval case with `faults=github:429` expecting `degraded` and a limitation mentioning the missing source; alert on degraded-rate and per-source failure rate; dashboard of evidence count by source.
- **Common wrong paths:** blaming the model; raising temperature; adding retries without honouring rate-limit headers.

</details>

---

<!-- skillup-branding:start -->
## About the mentor

**Sanjay Negi** brings 23+ years of industry experience and helps experienced software engineers and technology leaders transition into high-value AI roles, including **AI Engineer**, **Forward Deployed Engineer**, and **GenAI Architect**. He has trained more than 1,100 experienced engineers.

<p align="center">
  <img src="../../docs/assets/SkillUpWithSanjay.png" alt="#SkillUpWithSanjay logo" width="60">
</p>

<p align="center">
  <strong>#SkillUpWithSanjay</strong><br>
  <a href="https://www.sanjaynegi.in" target="_blank" rel="noopener noreferrer">Website</a>
  &nbsp;&middot;&nbsp;
  <a href="https://www.linkedin.com/in/sanjay-negi-ai/" target="_blank" rel="noopener noreferrer">LinkedIn</a>
</p>
<!-- skillup-branding:end -->
