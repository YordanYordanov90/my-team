from __future__ import annotations

import asyncio
from pathlib import Path

import yaml

from core.execution import ExecutionEngine, ExecutionServices
from core.runtime import AgentRuntime
from integrations.slack import SlackService, dm_event
from settings import ConfigValidationError, load_settings
from storage import Storage
from tools.registry import build_default_registry
from tools.setup import register_core_tools


def test_dm_flow_with_extra_role(tmp_path: Path, agents_dir, three_app_env, three_app_config):
    config_path, _ = three_app_config
    data = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    data["slack_bindings"].append(
        {
            "agent_id": "product",
            "slack_app_id": "A-TEST-CLONE",
            "bot_user_id": "U-BOT-TEST",
            "enabled": False,
            "bot_token_env": "PRODUCT_SLACK_BOT_TOKEN",
            "app_token_env": "PRODUCT_SLACK_APP_TOKEN",
        }
    )
    bad_path = tmp_path / "dup-bind.yaml"
    bad_path.write_text(yaml.safe_dump(data), encoding="utf-8")
    import pytest

    with pytest.raises(ConfigValidationError):
        load_settings(env=three_app_env, config_path=bad_path, agents_dir=agents_dir)

    settings = load_settings(env=three_app_env, config_path=config_path, agents_dir=agents_dir)
    db = tmp_path / "flow.sqlite3"
    settings = settings.model_copy(update={"database_path": db})
    storage = Storage(db)
    storage.initialize()
    registry = build_default_registry()
    register_core_tools(registry, settings)
    runtime = AgentRuntime(settings, registry)
    engine = ExecutionEngine(
        ExecutionServices(settings, storage, runtime, registry, fixed_reply_only=True)
    )
    service = SlackService(settings, engine=engine)

    async def run() -> None:
        await service.start()
        await service.dispatch_for_tests(
            "product",
            dm_event(
                user_id=three_app_env["SLACK_OWNER_USER_ID"],
                channel_id="D-FLOW",
                text="status?",
            ),
        )
        await asyncio.sleep(0.05)

    asyncio.run(run())
    assert storage.list_recent_root_runs()