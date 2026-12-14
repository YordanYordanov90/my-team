"""Pydantic AI agent construction and execution."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any, Protocol

from openai import AsyncOpenAI
from pydantic_ai import Agent, RunUsage, UsageLimits
from pydantic_ai.models.test import TestModel

from settings import AgentDefinition, AppSettings
from storage import HistoryMessage
from tools.registry import ToolExecutionContext, ToolRegistry

logger = logging.getLogger(__name__)


class ModelFactory(Protocol):
    def __call__(self, settings: AppSettings, agent: AgentDefinition) -> Any: ...


def default_model_factory(settings: AppSettings, agent: AgentDefinition) -> Any:
    if not settings.env.model_execution_enabled:
        return TestModel()
    from pydantic_ai.models.openai import OpenAIResponsesModel
    from pydantic_ai.providers.openai import OpenAIProvider

    model_name = agent.model or settings.env.openai_model
    client = AsyncOpenAI(
        api_key=settings.env.openai_api_key,
        max_retries=0,
        timeout=settings.limits.run_deadline_seconds,
    )
    return OpenAIResponsesModel(model_name, provider=OpenAIProvider(openai_client=client))


@dataclass
class RuntimeResult:
    text: str
    usage: dict[str, Any]


class AgentRuntime:
    def __init__(
        self,
        settings: AppSettings,
        registry: ToolRegistry,
        *,
        model_factory: ModelFactory | None = None,
    ) -> None:
        self.settings = settings
        self.registry = registry
        self.model_factory = model_factory or default_model_factory

    def usage_limits(self) -> UsageLimits:
        limits = self.settings.limits
        return UsageLimits(
            request_limit=limits.max_model_responses,
            total_tokens_limit=limits.max_total_tokens,
        )

    def build_agent(
        self,
        agent_def: AgentDefinition,
        *,
        tools: list[Any] | None = None,
        peer_ids: tuple[str, ...] = (),
    ) -> Agent:
        model = self.model_factory(self.settings, agent_def)
        instructions = agent_def.instructions
        if peer_ids:
            instructions += (
                f"\nAvailable peer IDs: {', '.join(peer_ids)}. Use delegate_task when a peer "
                "can contribute to the owner's request. Reuse returned evidence IDs in later "
                "handoffs and synthesize the findings you receive."
            )
        return Agent(model, instructions=instructions, tools=tools or [], max_tool_concurrency=1)

    async def run_agent(
        self,
        agent_def: AgentDefinition,
        *,
        user_prompt: str,
        history: list[HistoryMessage],
        deps: Any = None,
        usage: RunUsage | None = None,
        tool_ctx: ToolExecutionContext | None = None,
        extra_tools: list[Any] | None = None,
    ) -> RuntimeResult:
        if usage is None:
            usage = RunUsage()
        tools = list(extra_tools or [])
        peer_ids = ()
        if tool_ctx is not None:
            if tool_ctx.agent_id != agent_def.id:
                raise ValueError("Tool context belongs to a different role")
            tools.extend(self.registry.model_tools(tool_ctx))
            peer_ids = tool_ctx.extras.get("peer_ids", ())
        agent = self.build_agent(agent_def, tools=tools, peer_ids=peer_ids)
        prompt = _format_prompt(history, user_prompt)
        try:
            result = await agent.run(
                prompt,
                deps=deps,
                usage=usage,
                usage_limits=self.usage_limits(),
            )
        except Exception as exc:
            logger.warning("Agent run failed for %s (%s)", agent_def.id, type(exc).__name__)
            raise
        finally:
            if self.model_factory is default_model_factory and self.settings.env.model_execution_enabled:
                await agent.model.client.close()
        return RuntimeResult(text=str(result.output), usage=_usage_dict(usage))


def _format_prompt(history: list[HistoryMessage], user_prompt: str) -> str:
    lines: list[str] = []
    for msg in history:
        lines.append(f"{msg.role} ({msg.author}): {msg.content}")
    lines.append(f"user (owner): {user_prompt}")
    return "\n".join(lines)


def _usage_dict(usage: RunUsage) -> dict[str, Any]:
    return {
        "requests": usage.requests,
        "total_tokens": usage.total_tokens,
    }


def safe_failure_message(exc: Exception) -> str:
    name = exc.__class__.__name__
    return f"Execution failed ({name}). Check logs and retry with a new message."
