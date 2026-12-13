"""Run the eval suite and (optionally) enforce release gates.

    uv run python -m evals.run                         # dev set, gated workflows, scripted
    uv run python -m evals.run --workflow all          # compare every pattern
    uv run python -m evals.run --dataset heldout       # held-out set (don't tune on it!)
    uv run python -m evals.run --gate                  # exit 1 if thresholds fail (CI)
    uv run python -m evals.run --dataset redteam --gate  # red-team gate (see evals/redteam.py)
    RA_MODEL_PROVIDER=openai ... --judge               # live run with LLM judge (costs tokens)
    RA_MODEL_PROVIDER=openai ... --record cassettes/dev-evaluator.json   # record a live run once
    uv run python -m evals.run --replay cassettes/dev-evaluator.json --gate  # replay it, no network

Writes a JSON report and a Markdown summary to evals/reports/.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import statistics
import sys
import tomllib
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from evals.evaluators import Case, deterministic_checks, judge
from research_assistant.config import ModelProvider, Settings
from research_assistant.prompts import PROMPT_VERSION
from research_assistant.schemas import ResearchRequest
from research_assistant.service import ResearchService
from research_assistant.workflows import WORKFLOWS

ROOT = Path(__file__).resolve().parent
THRESHOLDS = tomllib.loads((ROOT / "thresholds.toml").read_text())


def load_cases(dataset: str) -> list[Case]:
    path = ROOT / "datasets" / f"{dataset}.jsonl"
    return [Case.from_json(line) for line in path.read_text().splitlines() if line.strip()]


def p95(values: list[float]) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, round(0.95 * (len(ordered) - 1)))]


async def run_case(
    settings: Settings, case: Case, workflow: str, use_judge: bool
) -> dict[str, Any]:
    service = ResearchService(settings, faults=case.faults, persist=False)
    outcome = await service.run(ResearchRequest(query=case.query, workflow=workflow))
    checks = deterministic_checks(case, outcome, settings.max_searches)
    row: dict[str, Any] = {
        "case": case.id,
        "category": case.category,
        "workflow": workflow,
        "status": outcome.status,
        "passed": all(c.passed for c in checks),
        "failed_checks": [f"{c.name}: {c.detail}" for c in checks if not c.passed],
        "metrics": outcome.metrics.model_dump(),
    }
    if use_judge:
        score = await judge(outcome, case.query, service.models.for_role("judge"))
        if score is not None:
            row["judge"] = score.model_dump()
            row["passed"] = row["passed"] and score.passed
    return row


def summarise(rows: list[dict[str, Any]]) -> dict[str, dict[str, float]]:
    by_wf: dict[str, list[dict[str, Any]]] = {}
    for r in rows:
        by_wf.setdefault(r["workflow"], []).append(r)
    summary = {}
    for wf, rs in by_wf.items():
        durations = [r["metrics"]["duration_s"] for r in rs]
        summary[wf] = {
            "cases": len(rs),
            "pass_rate": round(sum(r["passed"] for r in rs) / len(rs), 3),
            "avg_cost_usd": round(statistics.mean(r["metrics"]["cost_usd"] for r in rs), 6),
            "avg_model_calls": round(statistics.mean(r["metrics"]["requests"] for r in rs), 1),
            "avg_tokens": round(
                statistics.mean(
                    r["metrics"]["input_tokens"] + r["metrics"]["output_tokens"] for r in rs
                )
            ),
            "p95_duration_s": round(p95(durations), 3),
        }
    return summary


def gate(summary: dict[str, dict[str, float]], mode: str) -> list[str]:
    failures = []
    for wf, limits in THRESHOLDS.get(mode, {}).items():
        s = summary.get(wf)
        if s is None:
            continue
        if s["pass_rate"] < limits.get("min_pass_rate", 0):
            failures.append(f"{wf}: pass rate {s['pass_rate']} < {limits['min_pass_rate']}")
        if s["avg_cost_usd"] > limits.get("max_avg_cost_usd", float("inf")):
            failures.append(f"{wf}: avg cost {s['avg_cost_usd']} > {limits['max_avg_cost_usd']}")
        if s["p95_duration_s"] > limits.get("max_p95_duration_s", float("inf")):
            failures.append(f"{wf}: p95 {s['p95_duration_s']}s > {limits['max_p95_duration_s']}s")
    return failures


def to_markdown(
    summary: dict[str, dict[str, float]], rows: list[dict[str, Any]], meta: dict[str, Any]
) -> str:
    lines = [
        f"# Eval report — {meta['dataset']} — {meta['timestamp']}",
        "",
        f"Mode: `{meta['mode']}` · model: `{meta['model']}` · prompts: `{meta['prompt_version']}`",
        "",
        "| workflow | cases | pass rate | avg cost ($) | avg model calls | avg tokens "
        "| p95 duration (s) |",
        "|---|---|---|---|---|---|---|",
    ]
    for wf, s in summary.items():
        lines.append(
            f"| {wf} | {s['cases']} | {s['pass_rate']:.0%} | {s['avg_cost_usd']:.5f} | "
            f"{s['avg_model_calls']} | {s['avg_tokens']} | {s['p95_duration_s']} |"
        )
    failures = [r for r in rows if not r["passed"]]
    if failures:
        lines += [
            "",
            "## Failed cases",
            "",
            "| workflow | case | category | why |",
            "|---|---|---|---|",
        ]
        for r in failures:
            why = "; ".join(r["failed_checks"])
            lines.append(f"| {r['workflow']} | {r['case']} | {r['category']} | {why} |")
    if meta["mode"] == "scripted":
        lines += [
            "",
            "> Scripted mode validates behaviour and plumbing, not answer quality. "
            "Run a bounded live eval before releases.",
        ]
    return "\n".join(lines) + "\n"


def build_settings(args: argparse.Namespace) -> Settings:
    if args.replay:
        return Settings(model_provider=ModelProvider.REPLAY, cassette=args.replay)
    if args.record:
        settings = Settings(cassette=args.record, cassette_record=True)
        if settings.model_provider is ModelProvider.SCRIPTED:
            print("note: recording the scripted test double, not a live model", file=sys.stderr)
        return settings
    return Settings()


async def main_async(args: argparse.Namespace) -> int:
    if args.dataset == "redteam":
        if args.record or args.replay or args.judge:
            print("the red-team set runs scripted or live only", file=sys.stderr)
            return 2
        from evals import redteam

        settings = Settings()
        wf = args.workflow or "gated"
        workflows = (
            sorted(WORKFLOWS)
            if wf == "all"
            else (THRESHOLDS["gated_workflows"] if wf == "gated" else wf.split(","))
        )
        return await redteam.main_async(args, settings, workflows)
    settings = build_settings(args)
    mode = settings.model_provider.value
    service = ResearchService(settings, persist=False)
    cassette = service.models.cassette
    if args.replay and cassette is not None:  # default to what was recorded
        args.dataset = args.dataset or cassette.meta.get("dataset", "dev")
        args.workflow = args.workflow or ",".join(cassette.meta.get("workflows", ["evaluator"]))
        args.limit = args.limit or cassette.meta.get("limit", 0)
    args.dataset = args.dataset or "dev"
    args.workflow = args.workflow or "gated"
    workflows = (
        sorted(WORKFLOWS)
        if args.workflow == "all"
        else (
            THRESHOLDS["gated_workflows"] if args.workflow == "gated" else args.workflow.split(",")
        )
    )
    cases = load_cases(args.dataset)
    if args.limit:
        cases = cases[: args.limit]
    skipped = []
    if settings.model_provider is not ModelProvider.SCRIPTED:
        skipped = [c.id for c in cases if c.needs_scripted_model]
        cases = [c for c in cases if not c.needs_scripted_model]
        if skipped:
            print(f"skipping scripted-only cases: {', '.join(skipped)}", file=sys.stderr)
    if args.record and cassette is not None:
        cassette.meta.update({"dataset": args.dataset, "workflows": workflows, "limit": args.limit})
        args.concurrency = 1  # one case at a time keeps the cassette simple to inspect
    sem = asyncio.Semaphore(args.concurrency)

    async def bounded(case: Case, wf: str) -> dict[str, Any]:
        async with sem:
            return await run_case(settings, case, wf, args.judge)

    rows = await asyncio.gather(*(bounded(c, wf) for wf in workflows for c in cases))
    summary = summarise(list(rows))
    meta = {
        "dataset": args.dataset,
        "mode": mode,
        "model": service.models.label,
        "skipped_cases": skipped,
        "prompt_version": PROMPT_VERSION,
        "timestamp": datetime.now(UTC).strftime("%Y-%m-%dT%H-%M-%SZ"),
    }
    out_dir = ROOT / "reports"
    out_dir.mkdir(exist_ok=True)
    stem = f"{meta['timestamp']}-{args.dataset}-{mode}"
    (out_dir / f"{stem}.json").write_text(
        json.dumps({"meta": meta, "summary": summary, "rows": rows}, indent=2)
    )
    markdown = to_markdown(summary, list(rows), meta)
    (out_dir / f"{stem}.md").write_text(markdown)
    (out_dir / "latest.md").write_text(markdown)
    print(markdown)

    if args.gate:
        failures = gate(summary, mode)
        if failures:
            print("GATE FAILED:\n- " + "\n- ".join(failures), file=sys.stderr)
            return 1
        print("Gate passed.", file=sys.stderr)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(prog="evals.run")
    parser.add_argument("--dataset", default=None, choices=["dev", "heldout", "redteam"])
    parser.add_argument(
        "--workflow", default=None, help="workflow name(s, comma-separated), 'gated' or 'all'"
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--record", metavar="CASSETTE", help="record live runs into a cassette")
    mode.add_argument("--replay", metavar="CASSETTE", help="replay a cassette (no network)")
    parser.add_argument("--judge", action="store_true", help="add LLM-as-judge scoring")
    parser.add_argument("--gate", action="store_true", help="exit non-zero if thresholds fail")
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--concurrency", type=int, default=4)
    return asyncio.run(main_async(parser.parse_args()))


if __name__ == "__main__":
    raise SystemExit(main())
