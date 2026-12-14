"""Single tool registry with role permissions and shared budgets."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any

from pydantic import BaseModel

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
    root_run_id: str
    channel_task: bool
    budget: ToolBudget
    extras: dict[str, Any] = field(default_factory=dict)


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

    async def invoke(
        self,
        tool_id: str,
        ctx: ToolExecutionContext,
        **kwargs: Any,
    ) -> Any:
        entry = self._tools.get(tool_id)
        if entry is None:
            raise PermissionError(f"Unknown tool {tool_id!r}")
        reg, handler = entry
        if ctx.agent_id not in reg.allowed_agents:
            raise PermissionError(f"Agent {ctx.agent_id!r} cannot use tool {tool_id!r}")
        ctx.budget.consume()
        return await handler(ctx, **kwargs)


def build_default_registry() -> ToolRegistry:
    return ToolRegistry()