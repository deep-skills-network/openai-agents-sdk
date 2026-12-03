"""Live-API adapters tested against recorded-shape responses (no network)."""

from __future__ import annotations

import httpx
import pytest
import respx

from research_assistant.schemas import SourceKind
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
