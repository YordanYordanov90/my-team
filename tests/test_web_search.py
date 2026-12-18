from __future__ import annotations

import asyncio

import pytest

from settings import AppSettings, EnvSettings, LocalConfig
from tools.registry import ToolBudget, ToolExecutionContext, ToolRegistry
from tools.setup import register_core_tools
from tools.web_search import SearchReference, SearchResult, search_web


async def _fake_provider(query: str) -> SearchResult:
    return SearchResult(
        status="ok",
        summary=f"Results for {query}",
        references=[SearchReference(url="https://example.com", title="Example")],
    )


def test_only_researcher_can_search():
    registry = ToolRegistry()
    register_core_tools(registry, AppSettings(env=EnvSettings(), agents={}, local=LocalConfig(), database_path="."))
    ctx = ToolExecutionContext(
        agent_id="product",
        run_id="r1",
        root_run_id="r1",
        channel_task=False,
        budget=ToolBudget(3),
    )
    with pytest.raises(PermissionError):
        asyncio.run(registry.invoke("search_web", ctx, query="widgets"))


def test_fake_provider_returns_links():
    result = asyncio.run(search_web("widgets", provider=_fake_provider))
    assert result.references[0].url.startswith("https://")