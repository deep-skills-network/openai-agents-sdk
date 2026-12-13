# Architecture

## Problem statement

Engineers spend hours researching technology choices across docs, GitHub and papers, then
write up a recommendation nobody can trace back to sources. The Engineering Research
Assistant produces a **cited, structured research brief** in minutes, with explicit
limitations, and every claim traceable to retrieved evidence.

### Requirements

| Type | Requirement | Where it is enforced |
|---|---|---|
| Functional | Plan research, gather evidence from web, GitHub and papers, write a cited brief | `workflows/` |
| Functional | Support follow-up questions in a session | `SingleAgent` + SDK sessions (module 2) |
| Functional | Deliver the brief to a recipient only after human approval | `tools/delivery.py` |
| Quality | Every citation resolves to retrieved evidence | `guardrails.citation_problems`, eval `grounded` |
| Reliability | One failing source degrades, never crashes, a run | `research_parallel`, `run_search` |
| Cost | Per-run cost cap, search cap, refinement cap | `budget.py` |
| Latency | Hard deadline below the hosting limit (Vercel: 300 s) | `RA_RUN_TIMEOUT_S`, `service._execute` |
| Security | Retrieved content is data, never instructions; no SSRF; no credentials in prompts | `tools/evidence.py`, `tools/safe_fetch.py`, `context.py` |
| Operability | Every run has an id, trace, metrics and a stored record | `service.py`, `observability.py`, `store.py` |
| Portability and testability | Same code live (OpenAI, Ollama), from recorded cassettes, or against a scripted test double | `llm/providers.py`, `llm/cassette.py` |

## Component view

```mermaid
flowchart LR
  subgraph Clients
    UI[Web UI<br/>public/index.html]
    CLI[CLI]
    NB[Notebooks]
    EV[Eval harness]
  end
  UI -- SSE --> API[FastAPI<br/>api.py]
  CLI --> SVC
  NB --> SVC
  EV --> SVC
  API --> SVC[ResearchService<br/>screening · deadline · trace · metrics]
  SVC --> WF{Workflow<br/>pattern}
  WF --> AG[Agents<br/>team.py]
  AG --> MF[ModelFactory]
  MF --> OAI[(OpenAI<br/>gpt-6-luna)]
  MF --> OLL[(Ollama<br/>local)]
  MF --> SCR[(Scripted<br/>test double)]
  MF --> RPL[(Replay<br/>cassettes)]
  AG --> TL[Function tools]
  TL --> SRC[Search providers]
  SRC --> TAV[(Tavily)]
  SRC --> WIKI[(Wikipedia)]
  SRC --> GH[(GitHub API)]
  SRC --> CR[(Crossref)]
  SRC --> FX[(Fixtures)]
  SVC --> ST[(SQLite run store)]
  SVC --> OBS[Logs · spans · OTel]
```

## Run lifecycle

```mermaid
sequenceDiagram
  participant C as Client
  participant S as ResearchService
  participant W as Workflow
  participant A as Agents/Tools
  C->>S: ResearchRequest(query, workflow)
  S->>S: screen_query (deterministic)
  S->>W: run(ctx) inside trace + deadline
  loop stages
    W->>A: ctx.run_agent(...)  (budget check, usage recorded)
    A-->>W: typed output (Pydantic)
    W-->>C: ProgressEvent (SSE)
  end
  W-->>S: Report or typed error
  S->>S: status mapping, metrics, persist
  S-->>C: result event (outcome + metrics)
```

## Three topologies (module 6)

| | Agent topology | Runtime topology | Deployment topology |
|---|---|---|---|
| Question | How do agents delegate? | How is work executed and resumed? | Where does code physically run? |
| This repo | Coded workflows + one manager pattern | One request = one bounded run, streamed | Single process: local, Docker or one Vercel function |
| Next step | — | Job queue + worker, durable state | Container service + queue + managed DB (Level 3) |

Multiple agents do **not** imply multiple services. All agents here run in one process.

## Key decisions

See [docs/adr](adr/). Summary:

1. Coded workflows by default; autonomy only where it earns its cost ([ADR-0001](adr/0001-workflows-before-autonomy.md)).
2. Free, swappable data sources behind one interface ([ADR-0002](adr/0002-free-swappable-sources.md)).
3. Live, cassette-replay and scripted-test-double modes behind one seam ([ADR-0003](adr/0003-scripted-test-double.md)).
4. Prompts, schemas and eval sets are versioned with code ([ADR-0004](adr/0004-versioning.md)).
5. Vercel serverless for the demo, with explicit limits ([ADR-0005](adr/0005-vercel-deployment.md)).

Proposed for Level 2 (see [design review](design-review.md)):

6. Clerk for identity; every authorization decision in the backend ([ADR-0006](adr/0006-clerk-identity.md)).
7. Role-based access control in a reviewed policy file ([ADR-0007](adr/0007-rbac-policy.md)).
8. AWS Lambda behind CloudFront for the production deployment ([ADR-0008](adr/0008-aws-runtime.md)).
9. GitHub Actions, Terraform and OIDC with gated environments ([ADR-0009](adr/0009-cicd-and-promotion.md)).
10. Layered defence against direct and indirect prompt injection ([ADR-0010](adr/0010-prompt-injection-defence.md)).
11. Postgres with pgvector, row-level security and saved chats ([ADR-0011](adr/0011-data-layer-pgvector.md)).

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
