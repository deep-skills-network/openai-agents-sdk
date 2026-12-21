# Self-paced modules

Work through the modules in order. Each one builds on the same application in `src/`.

| Module | Lab IDs | Time | Live API cost (≈) |
|---|---|---|---|
| [M00 Setup and primer](m00-setup/) | L00.1 | 1.5–2 h | ₹1 |
| [M01 First agent](m01-first-agent/) | L01.1 | 3–4 h | ₹3 |
| [M02 Structured outputs and chaining](m02-structured-chaining/) | L02.1 | 2–3 h | ₹3 |
| [M03 Workflow patterns](m03-workflow-patterns/) | L03.1 | 4–5 h | ₹8 |
| [M04 Evaluation engineering](m04-evaluation/) | L04.1 | 3–4 h | ₹15 |
| [M05 Security and resilience](m05-security-resilience/) | L05.1 | 3 h | ₹3 |
| [M06 Architecture and deployment](m06-architecture-deployment/) | L06.1 | 3 h | ₹2 (Vercel Hobby is free) |
| [M07 Observability and AgentOps](m07-observability/) | L07.1 | 2–3 h | ₹12 |
| [M08 Production readiness](m08-production-readiness/) | L08.1 | 3 h | ₹0–12 (recording a cassette) |

**Run the labs live.** The course is about how real models behave inside engineered systems,
so every lab is designed for live mode (`gpt-6-luna`, or a local model through Ollama). Costs
above are estimates at `gpt-6-luna` list prices (checked 2026-12-03) with the default budgets;
every run reports its actual cost (`--metrics`). Each module README has a table showing which
sections need a real model and which are deterministic by design.

Every lab also runs in **scripted mode**, a deterministic test double that needs no key. Use it
to explore before you configure keys, and for fault-injection exercises. Its outputs show the
mechanics, never model quality. See [docs/testing-modes.md](../docs/testing-modes.md).

## Before you start

Set up once with [docs/getting-started.md](../docs/getting-started.md): install uv, run
`uv sync --all-groups`, create `.env`, and check that `uv run research-assistant workflows` works.

## How you work through a module

1. **Read the module README:** why it matters, objectives, and the tasks with "done when".
2. **Open `lab.ipynb`**, in either editor:
   - **VS Code:** open the repo folder (not a single file), open the lab, then **Select Kernel →
     Python Environments → `.venv`**. Accept the recommended extensions the first time.
   - **JupyterLab:** run `uv run jupyter lab` from the repo root, then open the lab from the file browser.

   Run the first cell and check the mode it reports (LIVE or SCRIPTED) before going on.
3. **Implement the exercise** in `exercise_mXX.py`, next to the lab.
4. **Check it:** `uv run pytest modules/<module> -m module` (for example `modules/m01-first-agent`).
   `-m module` selects the autograder checks; add `-k <word>` to run a subset. In VS Code, use the
   **Testing** panel instead. `skipped` means not attempted yet; a failure names the rule you missed.
5. **Do the quiz and the case study**, answering before you open the collapsed answers.

A module is done when every task's "done when" holds, its autograder passes with no `skipped`
checks, and you've answered the quiz and the case study before opening the answers. Keep your
predictions, notes and design sketches in one file or notebook of your own; M08's architecture
review draws on them.

## If you're stuck

Work down this list; each step usually answers the one before it.

1. **The module's hints**, in order: H1 (where to look), H2 (mechanism), H3 (near-solution).
2. **The failing check's message.** Run only that check with `-k <word>` and `-x`; it names the
   rule you missed and shows what your code returned.
3. **Scripted mode.** If a live run behaves oddly, run the same cell or command with
   `RA_MODEL_PROVIDER=scripted` to separate your code from model behaviour
   ([docs/testing-modes.md](../docs/testing-modes.md)).
4. **Setup problems:** the troubleshooting table in
   [docs/getting-started.md](../docs/getting-started.md#troubleshooting).
5. **Still stuck, or found a mistake in the course:** open an issue on this repository with the
   module, the exact command or cell, and the full output. Don't paste your `.env` or any key.

## When you've finished the course

You've finished when `uv run pytest modules -m module` passes with nothing skipped, and you've
scored your M08 architecture review against its rubric and compared it with the model answer.

## Each module contains

| File | What it is |
|---|---|
| `README.md` | Objectives, tasks with "done when", success criteria, hint ladder, production note |
| `lab.ipynb` | Guided notebook. **Predict before you run** cells are marked with 🔮 |
| `exercise_mXX.py` | Your code. Replace each `raise NotImplementedError` |
| `check_mXX.py` | Autograder: `uv run pytest modules/<module> -m module` |
| `quiz.md` | Scenario questions with misconception-based options |
| `case-study.md` | A silent production failure to diagnose from telemetry (OHIFP method) |

Quiz answers (with why each wrong option is tempting) and case-study reveals are at the end of
each file, collapsed: commit to your answer before you open them. Exercise solutions are not
published; the autograder is your feedback, and every check says which rule you missed.

## The debugging method used in every case study (OHIFP)

1. **Observe**: what changed, who is affected, since when?
2. **Hypothesise**: three or more causes across layers (data, prompt, model, tool, infra, cost controls).
3. **Isolate**: find the first span or stage where output diverges; diff against the last good version.
4. **Fix**: the smallest safe change; roll back first if impact is high.
5. **Prevent**: add an automated detection (test, eval case, alert or CI gate).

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
