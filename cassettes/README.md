# Cassettes

Recorded live runs, replayed deterministically in CI. How they work and when to re-record:
[docs/testing-modes.md](../docs/testing-modes.md).

Record (live keys in `.env`; about ₹10–20 for the 20-case dev set at default budgets, an estimate):

```bash
uv run python -m evals.run --workflow evaluator --record cassettes/dev-evaluator.json
```

Replay (no keys, no network):

```bash
uv run python -m evals.run --replay cassettes/dev-evaluator.json --gate
```

CI replays every `cassettes/*.json` on each pull request. Re-record after any intended change
to prompts, schemas, tools or the model, and review the diff before committing.

---

<!-- skillup-branding:start -->
## About the mentor

**Sanjay Negi** brings 23+ years of industry experience and helps experienced software engineers and technology leaders transition into high-value AI roles, including **AI Engineer**, **Forward Deployed Engineer**, and **GenAI Architect**. He has trained more than 1,100 experienced engineers.

<p align="center">
  <img src="../docs/assets/SkillUpWithSanjay.png" alt="#SkillUpWithSanjay logo" width="60">
</p>

<p align="center">
  <strong>#SkillUpWithSanjay</strong><br>
  <a href="https://www.sanjaynegi.in" target="_blank" rel="noopener noreferrer">Website</a>
  &nbsp;&middot;&nbsp;
  <a href="https://www.linkedin.com/in/sanjay-negi-ai/" target="_blank" rel="noopener noreferrer">LinkedIn</a>
</p>
<!-- skillup-branding:end -->
