"""Bounded web search for Researcher."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlsplit

from openai import APIError, AsyncOpenAI
from pydantic_ai import RunUsage

from settings import AppSettings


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
    if len(query) > 500:
        return SearchResult(status="error", summary="Search query exceeds 500 characters")
    return await provider(query)


async def search_openai(
    query: str, settings: AppSettings, usage: RunUsage, agent_id: str,
) -> SearchResult:
    limits = settings.limits
    remaining = limits.max_total_tokens - usage.total_tokens
    if usage.requests >= limits.max_model_responses or remaining < 16:
        return SearchResult(status="unavailable", summary="Task model budget exhausted")
    model = settings.agents[agent_id].model or settings.env.openai_model
    usage.requests += 1
    try:
        async with AsyncOpenAI(
            api_key=settings.env.openai_api_key, max_retries=0,
            timeout=limits.run_deadline_seconds,
        ) as client:
            response = await client.responses.create(
                model=model, input=query, tools=[{"type": "web_search"}],
                tool_choice="required", max_tool_calls=1, store=False,
                max_output_tokens=min(1000, remaining),
            )
    except APIError as exc:
        return SearchResult(status="unavailable", summary=f"Web search unavailable ({type(exc).__name__})")
    if response.usage:
        usage.input_tokens += response.usage.input_tokens
        usage.output_tokens += response.usage.output_tokens
    references: dict[str, SearchReference] = {}
    for item in response.output:
        if item.type != "message":
            continue
        for content in item.content:
            if content.type != "output_text":
                continue
            for citation in content.annotations:
                if citation.type == "url_citation" and urlsplit(citation.url).scheme in {"http", "https"}:
                    references[citation.url] = SearchReference(citation.url, citation.title)
    if not references:
        return SearchResult(status="unavailable", summary="Web search returned no verifiable sources")
    return SearchResult("completed", response.output_text, list(references.values())[:10])
