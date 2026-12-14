"""Safe public HTTP(S) page reads."""

from __future__ import annotations

import ipaddress
import socket
from collections.abc import Callable
from dataclasses import dataclass
from urllib.parse import urlparse

import aiohttp


class WebReadError(Exception):
    pass


@dataclass
class WebReadResult:
    url: str
    text: str


def _host_is_public(hostname: str, resolver: Callable[[str], list[str]] | None = None) -> str:
    if not hostname:
        raise WebReadError("Invalid URL host")
    lowered = hostname.lower()
    if lowered in {"localhost"} or lowered.endswith(".local"):
        raise WebReadError("Local destinations are not allowed")
    try:
        literal = ipaddress.ip_address(lowered)
        if literal.is_private or literal.is_loopback or literal.is_link_local or literal.is_reserved:
            raise WebReadError("Non-public destination")
    except ValueError:
        pass
    try:
        if resolver is not None:
            infos = resolver(hostname)
        else:
            infos = socket.getaddrinfo(hostname, None)
    except OSError as exc:
        raise WebReadError("Could not resolve host") from exc
    for info in infos:
        ip = info[4][0]
        addr = ipaddress.ip_address(ip)
        if addr.is_private or addr.is_loopback or addr.is_link_local or addr.is_reserved:
            raise WebReadError("Non-public destination")
    return hostname


def validate_public_url(url: str, resolver: Callable[[str], list[str]] | None = None) -> str:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        raise WebReadError("Only HTTP(S) URLs are allowed")
    if parsed.username or parsed.password:
        raise WebReadError("Credentials in URLs are not allowed")
    _host_is_public(parsed.hostname or "", resolver=resolver)
    return url


async def read_public_page(
    url: str,
    *,
    session: aiohttp.ClientSession | None = None,
    resolver: Callable[[str], list[str]] | None = None,
    max_bytes: int = 200_000,
    timeout_seconds: float = 8.0,
) -> WebReadResult:
    validate_public_url(url, resolver=resolver)
    own_session = session is None
    session = session or aiohttp.ClientSession(
        timeout=aiohttp.ClientTimeout(total=timeout_seconds),
        trust_env=False,
    )
    try:
        async with session.get(url, allow_redirects=True) as response:
            final_url = str(response.url)
            validate_public_url(final_url, resolver=resolver)
            if response.content_type and not any(
                response.content_type.startswith(p) for p in ("text/", "application/json")
            ):
                raise WebReadError("Unsupported content type")
            raw = await response.content.read(max_bytes + 1)
            if len(raw) > max_bytes:
                raise WebReadError("Response too large")
            text = raw.decode("utf-8", errors="replace")
            return WebReadResult(url=final_url, text=text[:20_000])
    finally:
        if own_session:
            await session.close()