"""Shared async HTTP with timeouts and bounded, polite retries.

Retries only what is retryable (timeouts, 429, 5xx), honours `Retry-After`
up to a cap, and never retries forever. Callers get a `ToolError` they can
turn into a degraded result instead of a crashed run.
"""

from __future__ import annotations

from typing import Any

import httpx
from tenacity import (
    AsyncRetrying,
    RetryCallState,
    retry_if_exception,
    stop_after_attempt,
    wait_exponential_jitter,
)

RETRYABLE_STATUS = {429, 500, 502, 503, 504}
MAX_RETRY_AFTER_S = 10.0


class ToolError(RuntimeError):
    """A tool failed in a way the workflow should handle, not crash on."""

    def __init__(
        self, source: str, message: str, *, retryable: bool = False, kind: str = "error"
    ) -> None:
        super().__init__(f"{source}: {message}")
        self.source = source
        self.retryable = retryable
        self.kind = kind  # "error" or "contract" (provider response shape changed)


def make_client(*, timeout_s: float, user_agent: str) -> httpx.AsyncClient:
    return httpx.AsyncClient(
        timeout=httpx.Timeout(timeout_s, connect=min(5.0, timeout_s)),
        headers={"User-Agent": user_agent},
        follow_redirects=False,  # redirects are an SSRF vector; follow explicitly if needed
    )


def _is_retryable(exc: BaseException) -> bool:
    if isinstance(exc, httpx.TimeoutException | httpx.TransportError):
        return True
    if isinstance(exc, httpx.HTTPStatusError):
        return exc.response.status_code in RETRYABLE_STATUS or _is_rate_limit_403(exc.response)
    return False


def _is_rate_limit_403(response: httpx.Response) -> bool:
    """GitHub signals primary rate limits with 403 + x-ratelimit-remaining: 0."""
    return response.status_code == 403 and response.headers.get("x-ratelimit-remaining") == "0"


def _wait(state: RetryCallState) -> float:
    exc = state.outcome.exception() if state.outcome else None
    if isinstance(exc, httpx.HTTPStatusError):
        header = exc.response.headers.get("Retry-After")
        if header and header.isdigit():
            return min(float(header), MAX_RETRY_AFTER_S)
    return wait_exponential_jitter(multiplier=0.5, max=4.0)(state)


async def request_json(
    client: httpx.AsyncClient,
    method: str,
    url: str,
    *,
    source: str,
    max_retries: int = 3,
    **kwargs: Any,
) -> Any:
    try:
        async for attempt in AsyncRetrying(
            retry=retry_if_exception(_is_retryable),
            stop=stop_after_attempt(max_retries),
            wait=_wait,
            reraise=True,
        ):
            with attempt:
                response = await client.request(method, url, **kwargs)
                response.raise_for_status()
                return response.json()
    except httpx.HTTPStatusError as exc:
        code = exc.response.status_code
        limited = code in RETRYABLE_STATUS or _is_rate_limit_403(exc.response)
        detail = f"HTTP {code}" + (" (rate limited)" if limited else "")
        raise ToolError(source, detail, retryable=limited) from exc
    except httpx.TimeoutException as exc:
        raise ToolError(source, "timed out", retryable=True) from exc
    except httpx.HTTPError as exc:
        raise ToolError(source, f"transport error: {type(exc).__name__}", retryable=True) from exc
    except ValueError as exc:  # invalid JSON
        raise ToolError(source, "invalid JSON response") from exc
    raise ToolError(source, "no response")  # pragma: no cover - loop always returns or raises
