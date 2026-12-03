"""M03 exercise: a free router and the voting pattern."""

from __future__ import annotations

from research_assistant.schemas import Critique, SourceKind

GITHUB_WORDS = ("github", "repo", "repository", "open-source", "open source", "library", "sdk")
PAPER_WORDS = ("paper", "papers", "study", "studies", "academic", "survey", "research")


def route_by_rules(query: str) -> list[SourceKind]:
    """Deterministic router: the cheapest adequate alternative to an LLM router.

    - always include WEB
    - add GITHUB if any GITHUB_WORDS appears in the query (case-insensitive)
    - add PAPERS if any PAPER_WORDS appears (case-insensitive)
    - order: WEB, GITHUB, PAPERS; no duplicates
    """
    raise NotImplementedError


def vote(critiques: list[Critique]) -> Critique:
    """Aggregate several independent reviews into one (parallelisation: voting).

    - verdict: "accept" only if a strict majority accepted; ties -> "revise"
    - score: the mean score, rounded to the nearest int
    - issues: unique issues ordered by how many reviewers raised them (most first),
      at most 8
    Raise ValueError for an empty list.
    """
    raise NotImplementedError
