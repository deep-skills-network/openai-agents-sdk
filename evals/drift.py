"""Tool-drift check: are the search providers still the world our cassettes recorded?

Replay proves our code still behaves the same against *recorded* tool outputs.
It cannot notice that the providers moved on. This check talks to the live
search APIs (never to a model, so it costs no tokens) and reports three kinds
of drift:

    shape     the response no longer matches its contract    → FAIL (exit 1)
    content   live results barely overlap the recorded ones  → WARN
    staleness a cassette is older than --max-age-days        → WARN

    uv run python -m evals.drift                       # contract probes + sampled cassettes
    uv run python -m evals.drift --sample 10           # sample more recorded searches
    uv run python -m evals.drift --staleness-only      # offline: cassette age only (CI)

Warnings are printed as GitHub Actions annotations when run in Actions, and a
Markdown summary is appended to $GITHUB_STEP_SUMMARY when it is set.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import random
import sys
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from research_assistant.config import SearchBackend, Settings
from research_assistant.schemas import SourceKind
from research_assistant.tools.http import ToolError, make_client
from research_assistant.tools.sources import SearchProvider, build_providers

CASSETTE_DIR = Path(__file__).resolve().parents[1] / "cassettes"
PROBES = {  # one stable query per source, so shape checks run even with no cassettes
    SourceKind.WEB: "large language model",
    SourceKind.GITHUB: "agent framework",
    SourceKind.PAPERS: "evaluating large language model agents",
}
DEFAULT_MIN_OVERLAP = 0.3  # URL Jaccard below this is reported as content drift
DEFAULT_MAX_AGE_DAYS = 30

Level = Literal["ok", "warn", "fail"]


@dataclass
class Finding:
    level: Level
    kind: str
    source: str
    detail: str


# ------------------------------------------------------------------ staleness


def check_staleness(cassette_dir: Path, max_age_days: int, now: datetime) -> list[Finding]:
    findings: list[Finding] = []
    for path in sorted(cassette_dir.glob("*.json")):
        try:
            meta = json.loads(path.read_text(encoding="utf-8")).get("meta", {})
            recorded = datetime.fromisoformat(meta["recorded_at"])
        except (KeyError, ValueError, json.JSONDecodeError) as exc:
            findings.append(Finding("warn", "staleness", path.name, f"unreadable meta: {exc}"))
            continue
        age = (now - recorded).days
        if age > max_age_days:
            findings.append(
                Finding(
                    "warn",
                    "staleness",
                    path.name,
                    f"recorded {age} days ago ({meta.get('model', '?')}); "
                    f"older than {max_age_days} days, consider re-recording",
                )
            )
        else:
            findings.append(Finding("ok", "staleness", path.name, f"{age} days old"))
    return findings


# --------------------------------------------------------------------- probes


def recorded_searches(cassette_dir: Path) -> list[tuple[SourceKind, int, str, list[str]]]:
    """(source, limit, query, recorded urls) for every successful recorded search."""
    out = []
    for path in sorted(cassette_dir.glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        for key, entries in data.get("search", {}).items():
            source, limit, query = key.split(":", 2)
            for entry in entries:
                if "hits" in entry:
                    urls = [h["url"] for h in entry["hits"]]
                    out.append((SourceKind(source), int(limit), query, urls))
                    break
    return out


def url_overlap(a: list[str], b: list[str]) -> float:
    sa, sb = set(a), set(b)
    return len(sa & sb) / len(sa | sb) if sa | sb else 1.0


async def probe(
    provider: SearchProvider, source: SourceKind, query: str, limit: int
) -> tuple[Finding, list[str] | None]:
    try:
        hits = await provider.search(query, limit)
    except ToolError as exc:
        if exc.kind == "contract":
            return Finding("fail", "shape", source.value, str(exc)), None
        # Outages and rate limits are not drift; report them without failing the job.
        return Finding("warn", "unavailable", source.value, str(exc)), None
    if not hits:
        return Finding("warn", "content", source.value, f"no results for {query!r}"), []
    return Finding("ok", "shape", source.value, f"{len(hits)} results for {query!r}"), [
        h.url for h in hits
    ]


async def check_live(
    settings: Settings, cassette_dir: Path, sample: int, min_overlap: float, seed: int
) -> list[Finding]:
    findings: list[Finding] = []
    async with make_client(
        timeout_s=settings.tool_timeout_s, user_agent=settings.http_user_agent
    ) as client:
        providers = build_providers(settings, client)
        for source, query in PROBES.items():
            finding, _ = await probe(providers[source], source, query, 3)
            findings.append(finding)

        recorded = recorded_searches(cassette_dir)
        for source, limit, query, urls in random.Random(seed).sample(
            recorded, min(sample, len(recorded))
        ):
            finding, live = await probe(providers[source], source, query, limit)
            if live is None or finding.level != "ok":
                findings.append(finding)
                continue
            overlap = url_overlap(urls, live)
            level: Level = "ok" if overlap >= min_overlap else "warn"
            findings.append(
                Finding(level, "content", source.value, f"URL overlap {overlap:.0%} for {query!r}")
            )
    return findings


# --------------------------------------------------------------------- output


def report(findings: list[Finding]) -> str:
    icon = {"ok": "✅", "warn": "⚠️", "fail": "❌"}
    lines = ["## Tool drift check", "", "| | Check | Source | Detail |", "|---|---|---|---|"]
    for f in findings:
        lines.append(f"| {icon[f.level]} | {f.kind} | {f.source} | {f.detail} |")
    fails = sum(f.level == "fail" for f in findings)
    warns = sum(f.level == "warn" for f in findings)
    lines += ["", f"**{fails} failure(s), {warns} warning(s)**"]
    return "\n".join(lines)


# CI plumbing, not application config: these two variables are set by GitHub Actions.
def annotate(findings: list[Finding]) -> None:
    if os.environ.get("GITHUB_ACTIONS") != "true":
        return
    for f in findings:
        if f.level != "ok":
            kind = "error" if f.level == "fail" else "warning"
            print(f"::{kind} title=Tool drift ({f.kind}, {f.source})::{f.detail}")


async def main_async(args: argparse.Namespace) -> int:
    findings = check_staleness(args.cassettes, args.max_age_days, datetime.now(UTC))
    if not args.staleness_only:
        settings = Settings()
        if settings.search_backend is SearchBackend.FIXTURE:
            print("note: fixture backend set; probing live providers instead", file=sys.stderr)
            settings = settings.model_copy(update={"search_backend": SearchBackend.WIKIPEDIA})
        findings += await check_live(
            settings, args.cassettes, args.sample, args.min_overlap, args.seed
        )
    text = report(findings)
    print(text)
    annotate(findings)
    if summary := os.environ.get("GITHUB_STEP_SUMMARY"):
        with Path(summary).open("a", encoding="utf-8") as fh:  # noqa: ASYNC230 - one tiny write
            fh.write(text + "\n")
    return 1 if any(f.level == "fail" for f in findings) else 0


def main() -> None:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--cassettes", type=Path, default=CASSETTE_DIR)
    parser.add_argument("--sample", type=int, default=6, help="recorded searches to re-run")
    parser.add_argument("--min-overlap", type=float, default=DEFAULT_MIN_OVERLAP)
    parser.add_argument("--max-age-days", type=int, default=DEFAULT_MAX_AGE_DAYS)
    parser.add_argument("--seed", type=int, default=0, help="sampling seed (reproducible runs)")
    parser.add_argument(
        "--staleness-only", action="store_true", help="no network: cassette age only"
    )
    sys.exit(asyncio.run(main_async(parser.parse_args())))


if __name__ == "__main__":
    main()
