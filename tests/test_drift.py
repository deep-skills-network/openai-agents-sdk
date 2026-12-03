"""The scheduled tool-drift check, run offline against mocked provider APIs."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta

import httpx
import respx

from evals.drift import check_live, check_staleness, url_overlap
from research_assistant.config import SearchBackend, Settings

WIKI = "https://en.wikipedia.org/w/api.php"
GITHUB = "https://api.github.com/search/repositories"
CROSSREF = "https://api.crossref.org/works"


def _settings() -> Settings:
    return Settings(search_backend=SearchBackend.WIKIPEDIA, _env_file=None)  # type: ignore[call-arg]


def _cassette(tmp_path, recorded_at: datetime, urls: list[str]) -> None:
    hits = [{"title": u, "url": u, "snippet": ""} for u in urls]
    (tmp_path / "dev.json").write_text(
        json.dumps(
            {
                "format": 2,
                "meta": {"recorded_at": recorded_at.isoformat(), "model": "gpt-x"},
                "model": {},
                "search": {"web:4:agent frameworks": [{"hits": hits}]},
            }
        )
    )


def _mock_healthy(wiki_titles: list[str]) -> None:
    respx.get(WIKI).mock(
        return_value=httpx.Response(
            200, json={"query": {"search": [{"title": t, "snippet": ""} for t in wiki_titles]}}
        )
    )
    repo = {
        "full_name": "o/r",
        "html_url": "https://github.com/o/r",
        "stargazers_count": 1,
        "pushed_at": None,
        "archived": False,
    }
    respx.get(GITHUB).mock(return_value=httpx.Response(200, json={"items": [repo]}))
    respx.get(CROSSREF).mock(
        return_value=httpx.Response(200, json={"message": {"items": [{"DOI": "10.1/x"}]}})
    )


def test_url_overlap() -> None:
    assert url_overlap(["a", "b"], ["a", "b"]) == 1.0
    assert url_overlap(["a", "b"], ["b", "c"]) == 1 / 3
    assert url_overlap([], []) == 1.0


def test_staleness(tmp_path) -> None:
    now = datetime(2026, 12, 3, tzinfo=UTC)
    _cassette(tmp_path, now - timedelta(days=45), [])
    [finding] = check_staleness(tmp_path, 30, now)
    assert finding.level == "warn" and "45 days" in finding.detail
    [finding] = check_staleness(tmp_path, 60, now)
    assert finding.level == "ok"


@respx.mock
async def test_healthy_providers_and_stable_content(tmp_path) -> None:
    _cassette(tmp_path, datetime.now(UTC), ["https://en.wikipedia.org/wiki/A"])
    _mock_healthy(["A"])
    findings = await check_live(_settings(), tmp_path, sample=5, min_overlap=0.3, seed=0)
    assert {f.level for f in findings} == {"ok"}
    assert any(f.kind == "content" and "100%" in f.detail for f in findings)


@respx.mock
async def test_content_drift_warns(tmp_path) -> None:
    _cassette(tmp_path, datetime.now(UTC), ["https://en.wikipedia.org/wiki/Old"])
    _mock_healthy(["New"])
    findings = await check_live(_settings(), tmp_path, sample=5, min_overlap=0.3, seed=0)
    content = [f for f in findings if f.kind == "content"]
    assert content and content[0].level == "warn"
    assert not any(f.level == "fail" for f in findings)


@respx.mock
async def test_shape_drift_fails(tmp_path) -> None:
    _mock_healthy([])
    respx.get(GITHUB).mock(return_value=httpx.Response(200, json={"repositories": []}))
    findings = await check_live(_settings(), tmp_path, sample=0, min_overlap=0.3, seed=0)
    failed = [f for f in findings if f.level == "fail"]
    assert failed and failed[0].source == "github" and "contract violation" in failed[0].detail


@respx.mock
async def test_outage_is_not_drift(tmp_path) -> None:
    _mock_healthy(["A"])
    respx.get(CROSSREF).mock(return_value=httpx.Response(404))
    findings = await check_live(_settings(), tmp_path, sample=0, min_overlap=0.3, seed=0)
    papers = next(f for f in findings if f.source == "papers")
    assert papers.level == "warn" and papers.kind == "unavailable"
