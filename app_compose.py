"""Wire storage, tools, runtime, and execution for main and tests."""

from __future__ import annotations

from core.execution import ExecutionEngine, ExecutionServices
from core.runtime import AgentRuntime
from settings import AppSettings
from storage import Storage
from tools.registry import ToolRegistry, build_default_registry
from tools.setup import register_core_tools


def build_execution_stack(settings: AppSettings) -> tuple[Storage, ToolRegistry, AgentRuntime, ExecutionEngine]:
    storage = Storage(settings.database_path)
    storage.initialize()
    registry = build_default_registry()
    register_core_tools(registry, settings)
    runtime = AgentRuntime(settings, registry)
    engine = ExecutionEngine(
        ExecutionServices(
            settings,
            storage,
            runtime,
            registry,
            fixed_reply_only=not settings.env.model_execution_enabled,
        )
    )
    return storage, registry, runtime, engine