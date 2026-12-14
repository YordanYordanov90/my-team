from __future__ import annotations

import asyncio
from pathlib import Path

from core.execution import ExecutionEngine, ExecutionServices
from core.runtime import AgentRuntime
from integrations.slack import SlackService, dm_event
from settings import load_settings
from storage import Storage
from tools.registry import build_default_registry


def _build_service(
    tmp_path: Path,
    env: dict[str, str],
    config_path: Path,
    agents_dir: Path,
) -> SlackService:
    settings = load_settings(env=env, config_path=config_path, agents_dir=agents_dir)
    db_path = tmp_path / "test.sqlite3"
    settings = settings.model_copy(update={"database_path": db_path})
    storage = Storage(db_path)
    storage.initialize()
    registry = build_default_registry()
    runtime = AgentRuntime(settings, registry)
    engine = ExecutionEngine(
        ExecutionServices(settings, storage, runtime, registry, fixed_reply_only=True)
    )
    service = SlackService(settings, engine=engine)
    return service


def test_owner_dm_gets_one_reply(one_app_env, one_app_config, agents_dir, tmp_path):
    config_path, _ = one_app_config
    service = _build_service(tmp_path, one_app_env, config_path, agents_dir)

    async def run() -> None:
        await service.start()
        await service.dispatch_for_tests(
            "product",
            dm_event(
                user_id=one_app_env["SLACK_OWNER_USER_ID"],
                channel_id="D-PRODUCT",
                text="Hello",
            ),
        )
        await asyncio.sleep(0.05)

    asyncio.run(run())
    client = service.client_for("product")
    assert len(client.posts) == 1
    assert "received your message" in client.posts[0]["text"].lower()


def test_unauthorized_user_gets_no_reply(one_app_env, one_app_config, agents_dir, tmp_path):
    config_path, _ = one_app_config
    service = _build_service(tmp_path, one_app_env, config_path, agents_dir)

    async def run() -> None:
        await service.start()
        await service.dispatch_for_tests(
            "product",
            dm_event(user_id="U-STRANGER", channel_id="D-PRODUCT", text="Hello"),
        )
        await asyncio.sleep(0.05)

    asyncio.run(run())
    assert service.client_for("product").posts == []


def test_wrong_workspace_gets_no_reply(one_app_env, one_app_config, agents_dir, tmp_path):
    config_path, _ = one_app_config
    service = _build_service(tmp_path, one_app_env, config_path, agents_dir)

    async def run() -> None:
        await service.start()
        await service.dispatch_for_tests(
            "product",
            dm_event(
                user_id=one_app_env["SLACK_OWNER_USER_ID"],
                channel_id="D-PRODUCT",
                text="Hello",
                team_id="T-OTHER",
            ),
        )
        await asyncio.sleep(0.05)

    asyncio.run(run())
    assert service.client_for("product").posts == []


def test_bot_message_gets_no_reply(one_app_env, one_app_config, agents_dir, tmp_path):
    config_path, _ = one_app_config
    service = _build_service(tmp_path, one_app_env, config_path, agents_dir)
    body = dm_event(
        user_id=one_app_env["SLACK_OWNER_USER_ID"],
        channel_id="D-PRODUCT",
        text="Hello",
    )
    body["event"]["bot_id"] = "B-BOT"

    async def run() -> None:
        await service.start()
        await service.dispatch_for_tests("product", body)
        await asyncio.sleep(0.05)

    asyncio.run(run())
    assert service.client_for("product").posts == []