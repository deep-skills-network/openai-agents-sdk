# Getting started

This guide takes you from a fresh machine to a running lab, and explains what each command
does and what you should see. Allow 20–30 minutes. It works on Windows, macOS and Linux.

You'll do six things:

1. [Install the tools](#1-install-the-tools)
2. [Get the code and install the project](#2-get-the-code-and-install-the-project)
3. [Choose a mode and create your `.env`](#3-choose-a-mode-and-create-your-env)
4. [Check that it works](#4-check-that-it-works)
5. [Open a lab, in VS Code or JupyterLab](#5-open-a-lab-in-vs-code-or-jupyterlab)
6. [Check your exercise](#6-check-your-exercise)

---

## 1. Install the tools

| Tool | Why you need it |
|---|---|
| **Git** | To clone the repository. |
| **uv** | Python's project manager for this course. It installs the right Python (3.12) and the exact dependency versions for you, so you don't need Python installed first. |
| **An editor** | VS Code (recommended), or JupyterLab, which `uv` installs for you. |

Install uv (commands from the [uv installation docs](https://docs.astral.sh/uv/getting-started/installation/), checked 2026-12-04):

```bash
# macOS and Linux
curl -LsSf https://astral.sh/uv/install.sh | sh
```

```powershell
# Windows (PowerShell)
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

Open a **new** terminal afterwards, so it picks up the updated `PATH`, and check:

```bash
uv --version
```

You should see a version number such as `uv 0.x.y`. If you see "command not found", see
[troubleshooting](#troubleshooting).

---

## 2. Get the code and install the project

```bash
git clone https://github.com/deep-skills-network/openai-agents-sdk.git
cd openai-agents-sdk
uv sync --all-groups
```

What each command does:

- `git clone …` downloads the repository; `cd openai-agents-sdk` moves into it. **Run every
  later command from this folder** (the repo root).
- `uv sync --all-groups` creates a virtual environment in `.venv/` inside the repo, downloads
  Python 3.12 into it if your machine doesn't have it, and installs every dependency at the
  exact version recorded in `uv.lock`. `--all-groups` adds the optional groups too: `dev`
  (pytest, ruff, pyright) and `notebooks` (JupyterLab and `ipykernel`, which VS Code needs to
  run notebooks). Everyone on the course gets an identical environment, which is how "works on
  my machine" problems are avoided (M00 explains why).

The first run takes a minute or two. Running it again later is fast and safe: it only changes
what's out of date.

### Why every command starts with `uv run`

`uv run <command>` runs a command **inside the project's `.venv`**, without you activating
anything, and first makes sure the environment matches `uv.lock`. So `uv run pytest` always uses
this project's pytest, never a different one on your machine.

### Activating the environment instead

If you prefer to activate the environment once per terminal, you can: `source .venv/bin/activate`
(macOS/Linux) or `.venv\Scripts\activate` (Windows). After that, `pytest` alone works. The course
docs always write `uv run` because it works either way.

---

## 3. Choose a mode and create your `.env`

The app reads its settings from a file named `.env` at the repo root. Create yours from the
template:

```bash
cp .env.example .env              # macOS and Linux
```

```powershell
Copy-Item .env.example .env       # Windows PowerShell   (cmd: copy .env.example .env)
```

`.env` holds your keys, so it's listed in `.gitignore` and never committed.

Then pick a mode. The course is designed for **live** mode; the other two need no key.

| Mode | Set in `.env` | Costs | Use it when |
|---|---|---|---|
| **Live, OpenAI** (recommended) | `RA_MODEL_PROVIDER=openai`, `OPENAI_API_KEY=sk-…`, and `RA_SEARCH_BACKEND=wikipedia` (keyless) or `tavily` with `TAVILY_API_KEY` | about ₹1–15 per lab at default budgets | doing the course |
| **Live, local model** | `RA_MODEL_PROVIDER=ollama`, then run `ollama pull qwen3:8b` once ([Ollama](https://ollama.com) must be installed and running) | free; needs a reasonably capable machine | you have no API budget |
| **Scripted** (the template's default) | `RA_MODEL_PROVIDER=scripted`, `RA_SEARCH_BACKEND=fixture` | free, offline | exploring before you have a key; tests and CI |

In scripted mode a deterministic test double plays the model's part, so every lab runs, but the
outputs show the mechanics, not how a real model behaves. [testing-modes.md](testing-modes.md)
explains all three modes, plus the cassette replay used in CI.

`RA_MAX_COST_USD` in `.env` caps the cost of each run (default $0.05): the app checks the spend
after each agent step and stops the run once it goes over.

### Overriding a setting for one command

Any setting in `.env` can be overridden for a single command with an environment variable. Some
module READMEs use this, for example to try a smaller search budget:

```bash
RA_MAX_SEARCHES=3 uv run research-assistant ask "Compare agent frameworks for production"
```

```powershell
# Windows PowerShell: set it for the session, run, then remove it
$env:RA_MAX_SEARCHES="3"
uv run research-assistant ask "Compare agent frameworks for production"
Remove-Item Env:RA_MAX_SEARCHES
```

Environment variables take precedence over `.env`.

---

## 4. Check that it works

Run these from the repo root:

```bash
uv run research-assistant workflows
```

**What it does:** lists the six workflow patterns the app implements. It makes no model calls,
so it's a quick check that the install worked. You should see six lines starting with
`single`, `chain`, `routing`, `parallel`, `orchestrator` and `evaluator`.

```bash
uv run research-assistant ask "Compare agent frameworks for production" --metrics
```

**What it does:** runs one full research request (the `chain` workflow by default) and prints
the brief. `--metrics` adds a JSON block with the run's facts: which `model` answered, how many
model calls (`requests`), tokens, searches and the cost.

**What you should see:** progress lines (`· Planned 5 searches…`), then a Markdown brief with
citation ids like `[W1]` and a Sources list, then the metrics. Check `"model"` in the metrics:
your OpenAI model, `ollama:…`, or `scripted`. If it says `scripted` and you expected live, your
`.env` isn't set as you think (see [troubleshooting](#troubleshooting)).

Optional, but worth doing once:

```bash
uv run research-assistant serve     # web UI at http://127.0.0.1:8000 (Ctrl+C to stop)
uv run pytest                       # the full test suite: deterministic, no network, no cost
```

`serve` starts the same app as a web service with a browser UI (M06 explains the API). `pytest`
runs the project's tests plus every module's autograder; on a fresh clone the autograder checks
show as **skipped** until you attempt the exercises.

---

## 5. Open a lab, in VS Code or JupyterLab

Each module's lab is a notebook: `modules/<module>/lab.ipynb`. Use whichever editor you prefer;
both run the same notebook in the same environment.

### Option A: VS Code (recommended)

1. **Open the repo folder:** *File → Open Folder…* → select `openai-agents-sdk`, or run `code .`
   from the repo root. Open the folder, not a single file, so the workspace settings apply.
2. **Install the recommended extensions** when VS Code offers them (Python, Jupyter, Ruff).
   If you missed the prompt: open the Extensions view and search `@recommended`.
3. **Open a lab**, for example `modules/m00-setup/lab.ipynb`.
4. **Select the kernel:** click **Select Kernel** (top right of the notebook) → **Python
   Environments** → the one in this repo's `.venv` (`.venv/bin/python` on macOS and Linux,
   `.venv\Scripts\python.exe` on Windows). VS Code remembers this choice for the notebook.
5. **Run the first code cell** (Shift+Enter). It prints which `.env` was loaded and whether
   you're in LIVE or SCRIPTED mode. Check it says what you expect before you go on.

Why VS Code works well for this course: the exercise file, the lab and the autograder sit side by
side, and the **Testing** panel (flask icon) can run each module's checks with a click (step 6).
The repo includes `.vscode/settings.json` so notebooks run from their own folder, as the labs
expect, and the Testing panel uses pytest.

### Option B: JupyterLab

```bash
uv run jupyter lab
```

**What it does:** starts JupyterLab from the project environment and opens it in your browser.
In the file browser on the left, go to `modules/m00-setup/` and open `lab.ipynb`. The kernel is
already the project's Python, because JupyterLab was started with `uv run`. Run the first cell
and check the mode, as above. Stop JupyterLab with Ctrl+C in the terminal.

### Working through a lab

- Run cells top to bottom (Shift+Enter). Labs use `await` directly in cells, which works in both
  editors.
- Cells marked 🔮 ask you to predict before running. Write your prediction down, run the cell,
  then open **Our answer** below it.
- If you edit `.env` (for example, to switch to live mode), **restart the kernel** (VS Code:
  *Restart* in the notebook toolbar; JupyterLab: *Kernel → Restart Kernel*). Settings are read
  when the kernel starts.

---

## 6. Check your exercise

Each module has an exercise file (`exercise_m00.py`, …) with functions to implement, and an
autograder (`check_m00.py`) that tests them.

**From the terminal:**

```bash
uv run pytest modules/m00-setup -m module
```

- `uv run pytest` runs pytest in the project environment.
- `modules/m00-setup` limits it to that module's folder.
- `-m module` selects only the autograder checks (tests marked `module`).

Add `-k <word>` to run only checks whose name contains that word (each module README says which),
and `-x` to stop at the first failure. Every check that fails says which rule you missed.

**From VS Code:** open the **Testing** panel, expand `modules` → your module → `check_mXX.py`,
and click ▶ next to a check, or the whole file. Failures show inline in the check file.

What the results mean:

| Result | Meaning |
|---|---|
| `skipped` | That part of the exercise still raises `NotImplementedError`. Expected on a fresh clone. |
| `passed` | Your code meets that rule. |
| `failed` | Read the message: it names the rule and shows what your code returned. |

---

## Troubleshooting

| Symptom | Likely cause and fix |
|---|---|
| `uv: command not found` | Open a new terminal after installing uv. On Windows, sign out and back in if a new terminal doesn't help. |
| The lab says SCRIPTED but you set `RA_MODEL_PROVIDER=openai` | The first cell prints which `.env` it loaded. Make sure the file is named exactly `.env` (not `.env.txt`), sits at the repo root, and that you restarted the kernel after editing it. |
| VS Code doesn't list `.venv` under Python Environments | Run `uv sync --all-groups` first (it creates `.venv`), then *Developer: Reload Window*. Make sure you opened the repo folder, not a single file. |
| VS Code asks to install `ipykernel` | You chose an interpreter outside the project. Pick the one in `.venv`, which already has it. |
| `ModuleNotFoundError: research_assistant` | The notebook or terminal isn't using the project's `.venv`. Select the `.venv` kernel, or prefix terminal commands with `uv run`. |
| Live runs fail with HTTP 401 | The API key in `.env` is wrong or missing. Check `OPENAI_API_KEY` (or `TAVILY_API_KEY`). |
| Ollama runs fail to connect | Start Ollama, and run `ollama pull qwen3:8b` (or set `RA_OLLAMA_MODEL` to a model you have). |
| `serve` says the port is in use | Use another port: `uv run research-assistant serve --port 8001`. |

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
