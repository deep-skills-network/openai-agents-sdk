"""Response contracts for the external search APIs.

Lenient parsing (`data.get("results", [])`) turns a provider-side rename into
an empty list: HTTP 200, no evidence, and a run that degrades with no error
anywhere. That is the silent failure these models exist to prevent.

Each model declares only the fields the adapters depend on (`extra="ignore"`,
so new provider fields are harmless). A missing or retyped field raises
`ToolError("... response contract violation ...")`, which the workflow reports
as a failed source and the run metrics count, instead of a quiet empty result.

Fields that a provider legitimately omits for some records (a paper without an
abstract, a repository without a licence) stay optional. Fields we cannot work
without are required. That line is a judgement call: write it down per field.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from research_assistant.tools.http import ToolError


class _Contract(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)


# ------------------------------------------------------------------ Tavily


class TavilyResult(_Contract):
    title: str
    url: str
    content: str


class TavilyResponse(_Contract):
    results: list[TavilyResult]


# --------------------------------------------------------------- Wikipedia


class WikipediaHit(_Contract):
    title: str
    snippet: str = ""


class WikipediaQuery(_Contract):
    search: list[WikipediaHit]


class WikipediaResponse(_Contract):
    query: WikipediaQuery


# ------------------------------------------------------------------ GitHub


class GitHubLicense(_Contract):
    spdx_id: str | None = None


class GitHubRepo(_Contract):
    full_name: str
    html_url: str
    description: str | None = None  # many repositories have none
    stargazers_count: int  # maintenance signals the writer relies on: required
    pushed_at: str | None  # null for empty repositories, but the key must exist
    archived: bool
    license: GitHubLicense | None = None  # unlicensed repositories return null


class GitHubSearchResponse(_Contract):
    items: list[GitHubRepo]


# ---------------------------------------------------------------- Crossref


class CrossrefAuthor(_Contract):
    family: str | None = None


class CrossrefDateParts(_Contract):
    date_parts: list[list[int | None]] = Field(alias="date-parts")


class CrossrefWork(_Contract):
    DOI: str
    title: list[str] = []  # some records are untitled
    author: list[CrossrefAuthor] = []
    issued: CrossrefDateParts | None = None
    container_title: list[str] = Field(default=[], alias="container-title")
    abstract: str = ""


class CrossrefMessage(_Contract):
    items: list[CrossrefWork]


class CrossrefResponse(_Contract):
    message: CrossrefMessage


# ------------------------------------------------------------------ helper


def parse_contract[T: BaseModel](model: type[T], data: Any, source: str) -> T:
    """Validate a raw API response, or raise a non-retryable `ToolError`.

    Not retryable: the same request will get the same shape back. The error
    names the first failing field path so the on-call engineer can see what
    the provider changed without reproducing the call.
    """
    try:
        return model.model_validate(data)
    except ValidationError as exc:
        first = exc.errors()[0]
        where = ".".join(str(p) for p in first["loc"]) or "<root>"
        raise ToolError(
            source,
            f"response contract violation at {where}: {first['msg']} "
            f"({exc.error_count()} error(s)); the provider API may have changed",
            retryable=False,
            kind="contract",
        ) from None
