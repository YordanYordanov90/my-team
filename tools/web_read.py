"""Public HTTP(S) page reads with destination checks before connecting."""

from __future__ import annotations

import asyncio
import ipaddress
import socket
from collections.abc import Callable
from dataclasses import dataclass
from urllib.parse import urljoin, urlsplit

import aiohttp


class WebReadError(Exception):
    pass


@dataclass
class WebReadResult:
    url: str
    text: str


def _check_address(address: str) -> None:
    ip = ipaddress.ip_address(address)
    if not ip.is_global or ip.is_multicast:
        raise WebReadError("Non-public destination")


def _parse_url(url: str):
    try:
        parsed = urlsplit(url)
        host = parsed.hostname
        port = parsed.port
    except ValueError as exc:
        raise WebReadError("Invalid URL") from exc
    if parsed.scheme not in {"http", "https"} or not host:
        raise WebReadError("Only absolute HTTP(S) URLs are allowed")
    if parsed.username is not None or parsed.password is not None:
        raise WebReadError("Credentials in URLs are not allowed")
    if host.rstrip(".") == "localhost" or host.rstrip(".").endswith(".local"):
        raise WebReadError("Local destinations are not allowed")
    try:
        ipaddress.ip_address(host)
    except ValueError:
        pass
    else:
        _check_address(host)
    return host, port


def validate_public_url(url: str, resolver=None) -> str:
    """Check a URL and resolved addresses for callers using an injected transport."""
    host, _ = _parse_url(url)
    try:
        infos = resolver(host) if resolver else socket.getaddrinfo(host, None)
    except OSError as exc:
        raise WebReadError("Could not resolve host") from exc
    if not infos:
        raise WebReadError("Could not resolve host")
    for info in infos:
        _check_address(info[4][0])
    return url


class PublicResolver(aiohttp.abc.AbstractResolver):
    """Supply the validated IPs directly to the connector."""

    def __init__(self, resolver: Callable | None = None) -> None:
        self.resolver = resolver

    async def resolve(self, host, port=0, family=socket.AF_INET):
        if self.resolver is None:
            infos = await asyncio.get_running_loop().getaddrinfo(
                host, port, family=family, type=socket.SOCK_STREAM,
            )
        else:
            infos = await asyncio.to_thread(self.resolver, host)
        if not infos:
            raise WebReadError("Could not resolve host")
        addresses = []
        for address_family, _, protocol, _, address in infos:
            _check_address(address[0])
            addresses.append({
                "hostname": host, "host": address[0], "port": port,
                "family": address_family, "proto": protocol,
                "flags": socket.AI_NUMERICHOST,
            })
        return addresses

    async def close(self) -> None:
        pass


async def read_public_page(
    url: str,
    *,
    session: aiohttp.ClientSession | None = None,
    resolver: Callable | None = None,
    max_bytes: int = 200_000,
    timeout_seconds: float = 8.0,
) -> WebReadResult:
    injected = session is not None
    if session is None:
        session = aiohttp.ClientSession(
            connector=aiohttp.TCPConnector(resolver=PublicResolver(resolver)),
            cookie_jar=aiohttp.DummyCookieJar(),
            trust_env=False,
        )
    try:
        async with asyncio.timeout(timeout_seconds):
            for _ in range(5):
                _parse_url(url)
                if injected:
                    await asyncio.to_thread(validate_public_url, url, resolver)
                async with session.get(url, allow_redirects=False) as response:
                    if response.status in {301, 302, 303, 307, 308}:
                        location = response.headers.get("Location")
                        if not location:
                            raise WebReadError("Redirect has no destination")
                        url = urljoin(url, location)
                        continue
                    response.raise_for_status()
                    if not response.content_type.startswith("text/"):
                        raise WebReadError("Unsupported content type")
                    body = bytearray()
                    async for chunk in response.content.iter_chunked(8192):
                        if len(body) + len(chunk) > max_bytes:
                            raise WebReadError("Response too large")
                        body.extend(chunk)
                    return WebReadResult(str(response.url), body.decode("utf-8", errors="replace")[:20_000])
            raise WebReadError("Too many redirects")
    except (aiohttp.ClientError, OSError, TimeoutError) as exc:
        raise WebReadError(f"Page retrieval failed ({type(exc).__name__})") from exc
    finally:
        if not injected:
            await session.close()
