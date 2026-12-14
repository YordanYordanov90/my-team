"""Register implemented tools on the shared registry."""

from __future__ import annotations

from core.delegation import DelegateTaskInput
from settings import AppSettings
from tools.registry import ToolExecutionContext, ToolRegistry
from tools.repository import RepositoryError, git_diff_file, read_repo_file
from tools.web_read import WebReadError, read_public_page
from tools.web_search import search_openai, search_web


def register_core_tools(registry: ToolRegistry, settings: AppSettings) -> None:
    async def read_file(ctx: ToolExecutionContext, alias: str, relative_path: str):
        try:
            return await read_repo_file(settings, alias=alias, relative_path=relative_path)
        except RepositoryError as exc:
            return {"status": "error", "message": str(exc)}

    async def git_diff(ctx: ToolExecutionContext, alias: str, relative_path: str):
        try:
            return await git_diff_file(settings, alias=alias, relative_path=relative_path)
        except RepositoryError as exc:
            return {"status": "error", "message": str(exc)}

    async def do_search(ctx: ToolExecutionContext, query: str):
        provider = ctx.extras.get("search_provider")
        if provider is None and settings.env.model_execution_enabled and ctx.usage is not None:
            async def provider(query: str):
                return await search_openai(query, settings, ctx.usage, ctx.agent_id)
        return await search_web(query, provider=provider)

    async def do_read(ctx: ToolExecutionContext, url: str):
        resolver = ctx.extras.get("dns_resolver")
        session = ctx.extras.get("http_session")
        try:
            return await read_public_page(url, session=session, resolver=resolver)
        except WebReadError as exc:
            return {"status": "error", "message": str(exc)}

    async def delegate(
        ctx: ToolExecutionContext, target_role: str, brief: str,
        evidence_refs: list[str] | None = None, expected_result: str = "",
    ):
        return await ctx.extras["delegate"](DelegateTaskInput(
            target_role=target_role, brief=brief,
            evidence_refs=evidence_refs or [], expected_result=expected_result,
        ))

    def assigned(tool_id: str) -> set[str]:
        return {agent.id for agent in settings.agents.values() if tool_id in agent.tools}

    registry.register(
        "read_repo_file",
        description="Read an approved file from a configured repository",
        allowed_agents=assigned("read_repo_file"),
        handler=read_file,
    )
    registry.register(
        "git_diff_file",
        description="Show unstaged git diff for an approved file",
        allowed_agents=assigned("git_diff_file"),
        handler=git_diff,
    )
    registry.register(
        "search_web",
        description="Search the public web for sources",
        allowed_agents=assigned("search_web"),
        handler=do_search,
    )
    registry.register(
        "read_web_page",
        description="Read a public web page",
        allowed_agents=assigned("read_web_page"),
        handler=do_read,
    )
    registry.register(
        "delegate_task",
        description="Ask an allowed peer to contribute; reuse evidence IDs returned by prior handoffs",
        allowed_agents={agent.id for agent in settings.agents.values() if agent.allowed_peers},
        handler=delegate,
    )
