"""Pydantic AI agent construction and execution."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any, Protocol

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

    model_name = agent.model or settings.env.openai_model
    return OpenAIResponsesModel(model_name)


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
    ) -> Agent:
        model = self.model_factory(self.settings, agent_def)
        return Agent(model, instructions=agent_def.instructions, tools=tools or [])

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
        usage = usage or RunUsage()
        tools = list(extra_tools or [])
        agent = self.build_agent(agent_def, tools=tools)
        prompt = _format_prompt(history, user_prompt)
        try:
            result = await agent.run(
                prompt,
                deps=deps,
                usage=usage,
                usage_limits=self.usage_limits(),
            )
        except Exception:
            logger.exception("Agent run failed for %s", agent_def.id)
            raise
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