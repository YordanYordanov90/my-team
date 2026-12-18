"""Single tool registry with role permissions and shared budgets."""

from __future__ import annotations

import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from inspect import Parameter, signature
from typing import Any, get_type_hints

from pydantic import BaseModel, create_model
from pydantic_ai import RunUsage, Tool

from core.progress import ProgressRecorder

ToolHandler = Callable[..., Awaitable[Any]]


@dataclass
class ToolBudget:
    max_tool_calls: int
    used_tool_calls: int = 0

    def consume(self) -> None:
        if self.used_tool_calls >= self.max_tool_calls:
            raise PermissionError("Tool call budget exhausted")
        self.used_tool_calls += 1


@dataclass
class ToolExecutionContext:
    agent_id: str
    run_id: str
    root_run_id: str
    channel_task: bool
    budget: ToolBudget
    extras: dict[str, Any] = field(default_factory=dict)
    usage: RunUsage | None = None
    progress: ProgressRecorder | None = None


class ToolRegistration(BaseModel):
    id: str
    description: str
    allowed_agents: set[str]
    handler: Any = None

    model_config = {"arbitrary_types_allowed": True}


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, tuple[ToolRegistration, ToolHandler]] = {}

    def register(
        self,
        tool_id: str,
        *,
        description: str,
        allowed_agents: set[str],
        handler: ToolHandler,
    ) -> None:
        self._tools[tool_id] = (
            ToolRegistration(id=tool_id, description=description, allowed_agents=allowed_agents),
            handler,
        )

    def ids_for_agent(self, agent_id: str) -> list[str]:
        return [
            tool_id
            for tool_id, (reg, _) in self._tools.items()
            if agent_id in reg.allowed_agents
        ]

    def model_tools(self, ctx: ToolExecutionContext) -> list[Tool]:
        return [
            self._model_tool(tool_id, ctx)
            for tool_id in self.ids_for_agent(ctx.agent_id)
            if tool_id != "delegate_task" or (ctx.channel_task and "delegate" in ctx.extras)
        ]

    def _model_tool(self, tool_id: str, ctx: ToolExecutionContext) -> Tool:
        registration, handler = self._tools[tool_id]
        hints = get_type_hints(handler)
        fields = {
            name: (hints[name], ... if parameter.default is Parameter.empty else parameter.default)
            for name, parameter in signature(handler).parameters.items()
            if name != "ctx"
        }
        inputs = create_model(f"{tool_id}_inputs", **fields)

        async def invoke(**kwargs: Any) -> Any:
            return await self.invoke(tool_id, ctx, **inputs.model_validate(kwargs).model_dump())

        return Tool.from_schema(
            invoke, tool_id, registration.description, inputs.model_json_schema(), sequential=True
        )

    async def invoke(
        self,
        tool_id: str,
        ctx: ToolExecutionContext,
        **kwargs: Any,
    ) -> Any:
        skip_progress = tool_id == "delegate_task"
        progress = ctx.progress

        def record_failure(outcome: str, invocation_id: str | None = None) -> None:
            if skip_progress or progress is None:
                return
            progress.tool_failed(
                run_id=ctx.run_id,
                root_run_id=ctx.root_run_id,
                tool_id=tool_id,
                invocation_id=invocation_id,
                outcome=outcome,
            )

        entry = self._tools.get(tool_id)
        if entry is None:
            record_failure("unknown_tool")
            raise PermissionError(f"Unknown tool {tool_id!r}")
        reg, handler = entry
        if ctx.agent_id not in reg.allowed_agents:
            record_failure("permission_denied")
            raise PermissionError(f"Agent {ctx.agent_id!r} cannot use tool {tool_id!r}")
        if tool_id == "delegate_task" and not ctx.channel_task:
            record_failure("permission_denied")
            raise PermissionError("Delegation is only available in channel tasks")
        try:
            ctx.budget.consume()
        except PermissionError:
            record_failure("budget_exhausted")
            raise

        invocation_id: str | None = None
        if not skip_progress and progress is not None:
            invocation_id = str(uuid.uuid4())
            progress.tool_started(
                run_id=ctx.run_id,
                root_run_id=ctx.root_run_id,
                tool_id=tool_id,
                invocation_id=invocation_id,
            )
        try:
            result = await handler(ctx, **kwargs)
        except Exception as exc:
            record_failure(type(exc).__name__, invocation_id)
            raise
        if not skip_progress and progress is not None and invocation_id is not None:
            progress.tool_completed(
                run_id=ctx.run_id,
                root_run_id=ctx.root_run_id,
                tool_id=tool_id,
                invocation_id=invocation_id,
            )
        return result


def build_default_registry() -> ToolRegistry:
    return ToolRegistry()
