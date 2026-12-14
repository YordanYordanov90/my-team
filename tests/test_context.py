from __future__ import annotations

from pydantic_ai.models.test import TestModel

from settings import AgentDefinition, AppSettings, load_settings
from storage import Storage


def echo_model(agent: AgentDefinition, _settings: AppSettings) -> TestModel:
    return TestModel(custom_output_text="ack")


def test_dm_history_isolated_per_app(three_app_env, three_app_config, agents_dir, tmp_path):
    config_path, _ = three_app_config
    settings = load_settings(env=three_app_env, config_path=config_path, agents_dir=agents_dir)
    db = tmp_path / "db.sqlite3"
    settings = settings.model_copy(update={"database_path": db})
    storage = Storage(db)
    storage.initialize()
    storage.save_message(
        workspace_id="T-WORKSPACE",
        scope_kind="dm",
        scope_id="D-PRODUCT",
        thread_ts=None,
        addressed_app_id="A-PRODUCT",
        author="owner",
        role="user",
        content="Secret code is ALPHA",
    )
    history = storage.load_history(
        workspace_id="T-WORKSPACE",
        scope_kind="dm",
        scope_id="D-PRODUCT",
        thread_ts=None,
        addressed_app_id="A-PRODUCT",
        message_limit=20,
        char_limit=12000,
    )
    assert "ALPHA" in history[0].content
    other = storage.load_history(
        workspace_id="T-WORKSPACE",
        scope_kind="dm",
        scope_id="D-RESEARCHER",
        thread_ts=None,
        addressed_app_id="A-RESEARCHER",
        message_limit=20,
        char_limit=12000,
    )
    assert other == []