"""M05 exercise: secret redaction and an SSRF-safe destination check."""

from __future__ import annotations

from collections.abc import Callable

REDACTED = "[REDACTED]"


def redact_secrets(text: str) -> str:
    """Replace credentials with "[REDACTED]" before text is logged or sent to a model.

    Must catch at least:
    - OpenAI-style keys:  sk-... (16+ chars of [A-Za-z0-9_-] after "sk-")
    - Tavily keys:        tvly-... (16+ alphanumerics)
    - GitHub tokens:      ghp_ / gho_ / ghu_ / ghs_ / ghr_ followed by 20+ alphanumerics
    - AWS access key ids: AKIA followed by 16 uppercase letters/digits
    - Bearer tokens:      "Bearer <token>" -> "Bearer [REDACTED]"
    Leave all other text unchanged. Running it twice must give the same result.
    """
    raise NotImplementedError


def is_public_destination(url: str, resolve: Callable[[str], list[str]]) -> bool:
    """True only if `url` is safe for an agent to fetch.

    - scheme must be https
    - no username/password in the URL
    - host must be present
    - every IP address for the host (a literal IP, or each address from
      `resolve(host)`) must be public: not private, loopback, link-local,
      reserved, multicast or unspecified
    `resolve` raising an exception means "not safe".
    """
    raise NotImplementedError
