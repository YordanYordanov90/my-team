"""Bounded web search for Researcher."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class SearchReference:
    url: str
    title: str = ""


@dataclass
class SearchResult:
    status: str
    summary: str
    references: list[SearchReference] = field(default_factory=list)


async def search_web(query: str, *, provider: Any | None = None) -> SearchResult:
    if not query.strip():
        return SearchResult(status="error", summary="Empty query")
    if provider is None:
        return SearchResult(status="unavailable", summary="Search provider not configured")
    return await provider(query)