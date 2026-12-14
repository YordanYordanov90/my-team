"""Register implemented tools on the shared registry."""

from __future__ import annotations

from settings import AppSettings
from tools.registry import ToolExecutionContext, ToolRegistry
from tools.repository import git_diff_file, read_repo_file
from tools.web_read import WebReadError, read_public_page
from tools.web_search import search_web


def register_core_tools(registry: ToolRegistry, settings: AppSettings) -> None:
    async def read_file(ctx: ToolExecutionContext, alias: str, relative_path: str):
        return await read_repo_file(settings, alias=alias, relative_path=relative_path)

    async def git_diff(ctx: ToolExecutionContext, alias: str, relative_path: str):
        return await git_diff_file(settings, alias=alias, relative_path=relative_path)

    async def do_search(ctx: ToolExecutionContext, query: str):
        provider = ctx.extras.get("search_provider")
        return await search_web(query, provider=provider)

    async def do_read(ctx: ToolExecutionContext, url: str):
        resolver = ctx.extras.get("dns_resolver")
        session = ctx.extras.get("http_session")
        try:
            return await read_public_page(url, session=session, resolver=resolver)
        except WebReadError as exc:
            return {"status": "error", "message": str(exc)}

    registry.register(
        "read_repo_file",
        description="Read an approved file from a configured repository",
        allowed_agents={"developer"},
        handler=read_file,
    )
    registry.register(
        "git_diff_file",
        description="Show unstaged git diff for an approved file",
        allowed_agents={"developer"},
        handler=git_diff,
    )
    registry.register(
        "search_web",
        description="Search the public web for sources",
        allowed_agents={"researcher"},
        handler=do_search,
    )
    registry.register(
        "read_web_page",
        description="Read a public web page",
        allowed_agents={"researcher"},
        handler=do_read,
    )