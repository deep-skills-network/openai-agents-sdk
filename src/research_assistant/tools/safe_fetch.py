"""Fetch a public web page without becoming an SSRF proxy.

An agent that can fetch "any URL the model chooses" can be talked into
fetching http://169.254.169.254/ (cloud metadata) or http://localhost:8080/admin.
Validation happens in code, before any request, every time.
"""

from __future__ import annotations

import asyncio
import ipaddress
import socket
from urllib.parse import urlsplit

import httpx

from research_assistant.tools.evidence import clean_text
from research_assistant.tools.http import ToolError


class UnsafeURLError(ValueError):
    pass


def _is_public_ip(ip: str) -> bool:
    addr = ipaddress.ip_address(ip)
    return not (
        addr.is_private
        or addr.is_loopback
        or addr.is_link_local
        or addr.is_multicast
        or addr.is_reserved
        or addr.is_unspecified
    )


async def validate_url(url: str, allowed_schemes: tuple[str, ...] = ("https",)) -> str:
    parts = urlsplit(url)
    if parts.scheme not in allowed_schemes:
        raise UnsafeURLError(f"scheme '{parts.scheme}' not allowed")
    if not parts.hostname:
        raise UnsafeURLError("missing host")
    if parts.username or parts.password:
        raise UnsafeURLError("credentials in URL not allowed")
    host = parts.hostname
    try:  # literal IP
        if not _is_public_ip(host):
            raise UnsafeURLError(f"non-public address {host}")
        return url
    except ValueError as exc:
        if isinstance(exc, UnsafeURLError):
            raise
    try:
        infos = await asyncio.to_thread(socket.getaddrinfo, host, parts.port or 443)
    except socket.gaierror as exc:
        raise UnsafeURLError(f"cannot resolve {host}") from exc
    for info in infos:
        ip = str(info[4][0])
        if not _is_public_ip(ip):
            raise UnsafeURLError(f"{host} resolves to non-public address {ip}")
    return url


async def fetch_text(
    client: httpx.AsyncClient,
    url: str,
    *,
    max_bytes: int = 200_000,
    allowed_schemes: tuple[str, ...] = ("https",),
) -> str:
    """Return cleaned page text, capped in size. Raises UnsafeURLError or ToolError.

    Note: DNS can change between validation and connection (rebinding). A
    production deployment also enforces egress rules at the network layer.
    """
    await validate_url(url, allowed_schemes)
    try:
        async with client.stream("GET", url) as response:
            if response.is_redirect:
                raise ToolError("fetch", "redirect not followed; fetch the target explicitly")
            response.raise_for_status()
            ctype = response.headers.get("content-type", "")
            if "text" not in ctype and "html" not in ctype:
                raise ToolError("fetch", f"unsupported content-type {ctype!r}")
            chunks: list[bytes] = []
            size = 0
            async for chunk in response.aiter_bytes():
                size += len(chunk)
                if size > max_bytes:
                    break
                chunks.append(chunk)
    except httpx.HTTPError as exc:
        raise ToolError("fetch", type(exc).__name__, retryable=True) from exc
    return clean_text(b"".join(chunks).decode("utf-8", errors="replace"), max_chars=4_000)
