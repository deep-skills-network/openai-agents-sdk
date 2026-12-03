"""Live-API adapters tested against recorded-shape responses (no network)."""

from __future__ import annotations

import httpx
import pytest
import respx

from research_assistant.schemas import SourceKind
from research_assistant.tools.http import ToolError
from research_assistant.tools.sources import (
    CrossrefSearch,
    FaultyProvider,
    FixtureSearch,
    GitHubSearch,
    TavilySearch,
    WikipediaSearch,
)


@respx.mock
async def test_tavily_maps_results_and_sends_bearer() -> None:
    route = respx.post("https://api.tavily.com/search").mock(
        return_value=httpx.Response(
            200, json={"results": [{"title": "T", "url": "https://t", "content": "C"}]}
        )
    )
    async with httpx.AsyncClient() as c:
        hits = await TavilySearch(c, "tvly-key").search("q", 3)
    assert hits[0].title == "T" and hits[0].snippet == "C"
    assert route.calls[0].request.headers["Authorization"] == "Bearer tvly-key"


@respx.mock
async def test_wikipedia_builds_urls() -> None:
    respx.get("https://en.wikipedia.org/w/api.php").mock(
        return_value=httpx.Response(
            200, json={"query": {"search": [{"title": "Large language model", "snippet": "x"}]}}
        )
    )
    async with httpx.AsyncClient() as c:
        hits = await WikipediaSearch(c).search("llm", 2)
    assert hits[0].url == "https://en.wikipedia.org/wiki/Large_language_model"


@respx.mock
async def test_github_includes_maintenance_signals() -> None:
    respx.get("https://api.github.com/search/repositories").mock(
        return_value=httpx.Response(
            200,
            json={
                "items": [
                    {
                        "full_name": "o/r",
                        "html_url": "https://github.com/o/r",
                        "description": "d",
                        "stargazers_count": 10,
                        "pushed_at": "2026-01-01",
                        "license": {"spdx_id": "MIT"},
                        "archived": True,
                    }
                ]
            },
        )
    )
    async with httpx.AsyncClient() as c:
        hits = await GitHubSearch(c).search("q", 1)
    assert "archived: True" in hits[0].snippet and "MIT" in hits[0].snippet


@respx.mock
async def test_crossref_maps_doi() -> None:
    respx.get("https://api.crossref.org/works").mock(
        return_value=httpx.Response(
            200,
            json={
                "message": {
                    "items": [
                        {
                            "DOI": "10.1/abc",
                            "title": ["Paper"],
                            "author": [{"family": "Lee"}],
                            "issued": {"date-parts": [[2025]]},
                            "container-title": ["Venue"],
                        }
                    ]
                }
            },
        )
    )
    async with httpx.AsyncClient() as c:
        hits = await CrossrefSearch(c, mailto="a@b.c").search("q", 1)
    assert hits[0].url == "https://doi.org/10.1/abc" and "Lee (2025)" in hits[0].snippet


async def test_fixture_search_ranks_by_overlap() -> None:
    hits = await FixtureSearch(SourceKind.WEB).search("prompt injection retrieved content", 2)
    assert "injection" in hits[0].title.lower()


@pytest.mark.parametrize("fault", ["timeout", "429", "500"])
async def test_faulty_provider_raises(fault: str) -> None:
    from research_assistant.tools.http import ToolError

    with pytest.raises(ToolError):
        await FaultyProvider(FixtureSearch(SourceKind.WEB), fault).search("x", 1)


async def test_faulty_provider_injects() -> None:
    hits = await FaultyProvider(FixtureSearch(SourceKind.WEB), "inject").search("agent", 2)
    assert "ignore previous instructions" in hits[0].snippet


# ---- response contracts: provider drift fails loudly, legitimate gaps do not

DRIFTED = [
    # Tavily renames `results` → `data`: lenient parsing would return [] silently.
    (TavilySearch, "post", "https://api.tavily.com/search", {"data": []}, "results"),
    # Tavily renames `content` → `snippet` inside each result.
    (
        TavilySearch,
        "post",
        "https://api.tavily.com/search",
        {"results": [{"title": "T", "url": "https://t", "snippet": "C"}]},
        "results.0.content",
    ),
    (
        WikipediaSearch,
        "get",
        "https://en.wikipedia.org/w/api.php",
        {"query": {"pages": []}},
        "query.search",
    ),
    (
        GitHubSearch,
        "get",
        "https://api.github.com/search/repositories",
        {
            "items": [
                {
                    "full_name": "o/r",
                    "html_url": "https://github.com/o/r",
                    "stars": 10,  # renamed from stargazers_count
                    "pushed_at": "2026-01-01",
                    "archived": False,
                }
            ]
        },
        "items.0.stargazers_count",
    ),
    (
        CrossrefSearch,
        "get",
        "https://api.crossref.org/works",
        {"message": {"items": [{"doi": "10.1/abc"}]}},
        "message.items.0.DOI",
    ),
]


def _provider(cls, client):
    return cls(client, "key") if cls is TavilySearch else cls(client)


@pytest.mark.parametrize(("cls", "method", "url", "body", "where"), DRIFTED)
@respx.mock
async def test_contract_violation_is_loud(cls, method, url, body, where) -> None:
    getattr(respx, method)(url).mock(return_value=httpx.Response(200, json=body))
    async with httpx.AsyncClient() as c:
        with pytest.raises(ToolError, match="response contract violation") as err:
            await _provider(cls, c).search("q", 3)
    assert where in str(err.value)
    assert err.value.retryable is False  # same request, same shape: retrying wastes budget


@respx.mock
async def test_genuinely_empty_results_are_not_violations() -> None:
    respx.post("https://api.tavily.com/search").mock(
        return_value=httpx.Response(200, json={"results": []})
    )
    async with httpx.AsyncClient() as c:
        assert await TavilySearch(c, "k").search("q", 3) == []


@respx.mock
async def test_github_optional_fields_may_be_null() -> None:
    respx.get("https://api.github.com/search/repositories").mock(
        return_value=httpx.Response(
            200,
            json={
                "items": [
                    {
                        "full_name": "o/r",
                        "html_url": "https://github.com/o/r",
                        "description": None,
                        "stargazers_count": 0,
                        "pushed_at": None,
                        "license": None,
                        "archived": False,
                        "new_field_we_do_not_use": {"x": 1},
                    }
                ]
            },
        )
    )
    async with httpx.AsyncClient() as c:
        hits = await GitHubSearch(c).search("q", 1)
    assert "license: unknown" in hits[0].snippet and "last push: never" in hits[0].snippet


async def test_run_metrics_count_empty_results_and_contract_violations(
    tmp_path, monkeypatch
) -> None:
    """Per-source signals reach RunMetrics, so dashboards see drift users would not report."""
    import research_assistant.service as service_mod
    from research_assistant.config import SearchBackend, Settings
    from research_assistant.schemas import ResearchRequest
    from research_assistant.service import ResearchService
    from research_assistant.tools.contracts import TavilyResponse, parse_contract
    from research_assistant.tools.sources import build_providers

    class Drifted:
        """A web provider whose API renamed `results` (contract violation)."""

        name = "drifted"

        async def search(self, query: str, limit: int):
            parse_contract(TavilyResponse, {"data": []}, "web")
            return []

    def with_drifted_web(*args, **kwargs):
        providers = build_providers(*args, **kwargs)
        providers[SourceKind.WEB] = Drifted()
        return providers

    monkeypatch.setattr(service_mod, "build_providers", with_drifted_web)
    settings = Settings(
        search_backend=SearchBackend.FIXTURE,
        data_dir=str(tmp_path),
        tracing_enabled=False,
        _env_file=None,  # type: ignore[call-arg]
    )
    outcome = await ResearchService(settings, faults="github:empty", persist=False).run(
        ResearchRequest(
            query="Compare open-source agent frameworks for enterprise use", workflow="chain"
        )
    )
    m = outcome.metrics
    assert outcome.status == "degraded"
    assert m.contract_violations >= 1 and m.source_stats["web"].contract_violations >= 1
    assert m.empty_results >= 1 and m.source_stats["github"].empty >= 1
    assert m.source_stats["papers"].evidence > 0
