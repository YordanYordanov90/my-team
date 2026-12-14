from __future__ import annotations

import asyncio

from pydantic_ai.models.test import TestModel

from core.execution import ExecutionEngine, ExecutionServices, IncomingMessage
from core.runtime import AgentRuntime
from settings import AgentDefinition, AppSettings, load_settings
from storage import RunStatus, Storage
from tools.registry import build_default_registry


def _make_test_model(settings: AppSettings, agent: AgentDefinition) -> TestModel:
    return TestModel(custom_output_text=f"Reply from {agent.name}")


def test_fake_model_uses_role_instructions(one_app_env, one_app_config, agents_dir, tmp_path):
    config_path, _ = one_app_config
    settings = load_settings(env=one_app_env, config_path=config_path, agents_dir=agents_dir)
    registry = build_default_registry()
    runtime = AgentRuntime(settings, registry, model_factory=_make_test_model)
    agent = settings.agents["product"]
    result = asyncio.run(
        runtime.run_agent(agent, user_prompt="Plan a feature", history=[])
    )
    assert "Product" in result.text


def test_runtime_failure_releases_slot(one_app_env, one_app_config, agents_dir, tmp_path):
    config_path, _ = one_app_config
    settings = load_settings(env=one_app_env, config_path=config_path, agents_dir=agents_dir)
    db = tmp_path / "db.sqlite3"
    settings = settings.model_copy(update={"database_path": db})
    storage = Storage(db)
    storage.initialize()

    def boom_factory(_settings, _agent):
        class Broken(TestModel):
            async def request(self, *args, **kwargs):
                raise TimeoutError("timed out")

        return Broken()

    registry = build_default_registry()
    runtime = AgentRuntime(settings, registry, model_factory=boom_factory)
    engine = ExecutionEngine(
        ExecutionServices(settings, storage, runtime, registry, fixed_reply_only=False)
    )

    class Poster:
        async def post_message(self, *, channel: str, text: str, thread_ts=None) -> None:
            return

        async def get_permalink(self, *, channel: str, message_ts: str) -> None:
            return None

    binding = settings.enabled_bindings[0]
    message = IncomingMessage(
        workspace_id=settings.env.slack_workspace_id,
        conversation_id="D",
        channel_id=None,
        user_id=settings.env.slack_owner_user_id,
        message_ts="1.0",
        thread_ts=None,
        text="Hello",
        is_dm=True,
        is_bot=False,
        subtype=None,
    )

    async def run() -> None:
        await engine.handle_message(binding, message, Poster())
        await asyncio.sleep(0.2)

    asyncio.run(run())
    runs = storage.list_recent_root_runs()
    assert runs[0].status == RunStatus.FAILED
    assert storage.get_active_root_run() is None