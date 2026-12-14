from __future__ import annotations

import asyncio

from core.execution import ExecutionEngine, ExecutionServices
from core.routing import select_lead_from_mentions
from core.runtime import AgentRuntime
from integrations.slack import SlackService, mention_event
from settings import load_settings
from storage import Storage
from tools.registry import build_default_registry


def test_first_mention_leads(three_app_env, three_app_config, agents_dir):
    config_path, _ = three_app_config
    settings = load_settings(env=three_app_env, config_path=config_path, agents_dir=agents_dir)
    text = "<@U-BOT-DEVELOPER> please help <@U-BOT-PRODUCT>"
    channel_id = settings.local.channels[0].channel_id
    lead = select_lead_from_mentions(settings, channel_id, text)
    assert lead is not None
    assert lead.agent_id == "developer"


def test_only_lead_app_runs(three_app_env, three_app_config, agents_dir, tmp_path):
    config_path, _ = three_app_config
    settings = load_settings(env=three_app_env, config_path=config_path, agents_dir=agents_dir)
    db = tmp_path / "db.sqlite3"
    settings = settings.model_copy(update={"database_path": db})
    storage = Storage(db)
    storage.initialize()
    registry = build_default_registry()
    runtime = AgentRuntime(settings, registry)
    engine = ExecutionEngine(
        ExecutionServices(settings, storage, runtime, registry, fixed_reply_only=True)
    )
    service = SlackService(settings, engine=engine)
    channel_id = settings.local.channels[0].channel_id
    body = mention_event(
        user_id=three_app_env["SLACK_OWNER_USER_ID"],
        channel_id=channel_id,
        text="<@U-BOT-PRODUCT> summarize",
    )

    async def run() -> None:
        await service.start()
        await service.dispatch_for_tests("product", body, channel_filter="channel")
        await service.dispatch_for_tests("researcher", body, channel_filter="channel")
        await service.dispatch_for_tests("developer", body, channel_filter="channel")
        await asyncio.sleep(0.05)

    asyncio.run(run())
    assert len(service.client_for("product").posts) == 1
    assert service.client_for("researcher").posts == []
    assert service.client_for("developer").posts == []