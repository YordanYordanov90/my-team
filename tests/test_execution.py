from __future__ import annotations

import asyncio
from pathlib import Path

from core.execution import ExecutionEngine, ExecutionServices, IncomingMessage
from core.runtime import AgentRuntime
from integrations.slack import RecordingClient
from settings import load_settings
from storage import DeliveryState, RequestKey, RunStatus, Storage
from tools.registry import build_default_registry


class _Poster:
    def __init__(self, client: RecordingClient) -> None:
        self._client = client

    async def post_message(self, *, channel: str, text: str, thread_ts: str | None = None) -> None:
        await self._client.chat_postMessage(channel=channel, text=text, thread_ts=thread_ts)

    async def get_permalink(self, *, channel: str, message_ts: str) -> str | None:
        return None


def _engine(tmp_path: Path, env, config_path, agents_dir, *, fixed: bool = True) -> tuple[ExecutionEngine, Storage, RecordingClient]:
    settings = load_settings(env=env, config_path=config_path, agents_dir=agents_dir)
    db = tmp_path / "db.sqlite3"
    settings = settings.model_copy(update={"database_path": db})
    storage = Storage(db)
    storage.initialize()
    registry = build_default_registry()
    runtime = AgentRuntime(settings, registry)
    client = RecordingClient()
    engine = ExecutionEngine(
        ExecutionServices(settings, storage, runtime, registry, fixed_reply_only=fixed)
    )
    return engine, storage, client


def _dm_message(env, ts: str = "10.0") -> IncomingMessage:
    return IncomingMessage(
        workspace_id=env["SLACK_WORKSPACE_ID"],
        conversation_id="D1",
        channel_id=None,
        user_id=env["SLACK_OWNER_USER_ID"],
        message_ts=ts,
        thread_ts=None,
        text="Hi",
        is_dm=True,
        is_bot=False,
        subtype=None,
    )


def test_duplicate_event_single_run(one_app_env, one_app_config, agents_dir, tmp_path):
    config_path, _ = one_app_config
    engine, _storage, client = _engine(tmp_path, one_app_env, config_path, agents_dir)
    binding = load_settings(env=one_app_env, config_path=config_path, agents_dir=agents_dir).enabled_bindings[0]
    poster = _Poster(client)

    async def run() -> None:
        await engine.handle_message(binding, _dm_message(one_app_env), poster)
        await engine.handle_message(binding, _dm_message(one_app_env), poster)
        await asyncio.sleep(0.05)

    asyncio.run(run())
    assert len(client.posts) == 1


def test_busy_reply_for_second_request(one_app_env, one_app_config, agents_dir, tmp_path):
    config_path, _ = one_app_config
    engine, storage, client = _engine(tmp_path, one_app_env, config_path, agents_dir)
    binding = load_settings(env=one_app_env, config_path=config_path, agents_dir=agents_dir).enabled_bindings[0]
    poster = _Poster(client)

    async def run() -> None:
        storage.claim_request(
            RequestKey(one_app_env["SLACK_WORKSPACE_ID"], "D1", "1.0"),
            agent_id="product",
            binding_agent_id="product",
            channel_id=None,
            thread_ts=None,
        )
        await engine.handle_message(binding, _dm_message(one_app_env, ts="2.0"), poster)
        await asyncio.sleep(0.05)

    asyncio.run(run())
    assert any("busy" in p["text"].lower() for p in client.posts)


def test_delivery_failure_keeps_result(one_app_env, one_app_config, agents_dir, tmp_path):
    config_path, _ = one_app_config
    engine, storage, client = _engine(tmp_path, one_app_env, config_path, agents_dir)
    binding = load_settings(env=one_app_env, config_path=config_path, agents_dir=agents_dir).enabled_bindings[0]

    class FailingPoster(_Poster):
        async def post_message(self, *, channel: str, text: str, thread_ts: str | None = None) -> None:
            raise RuntimeError("slack down")

    async def run() -> None:
        await engine.handle_message(binding, _dm_message(one_app_env), FailingPoster(client))
        await asyncio.sleep(0.05)

    asyncio.run(run())
    run = storage.get_active_root_run()
    assert run is None
    rows = storage.list_recent_root_runs()
    assert rows[0].status == RunStatus.COMPLETED
    assert rows[0].delivery_state == DeliveryState.FAILED