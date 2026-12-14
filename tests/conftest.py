from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from settings import ROOT_DIR


@pytest.fixture
def agents_dir(tmp_path: Path) -> Path:
    src = ROOT_DIR / "agents"
    dest = tmp_path / "agents"
    dest.mkdir()
    for path in src.glob("*.yaml"):
        (dest / path.name).write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
    return dest


def _write_config(tmp_path: Path, payload: dict) -> Path:
    path = tmp_path / "config.local.yaml"
    path.write_text(yaml.safe_dump(payload), encoding="utf-8")
    return path


@pytest.fixture
def one_app_env() -> dict[str, str]:
    return {
        "SLACK_WORKSPACE_ID": "T-WORKSPACE",
        "SLACK_OWNER_USER_ID": "U-OWNER",
        "PRODUCT_SLACK_BOT_TOKEN": "xoxb-product",
        "PRODUCT_SLACK_APP_TOKEN": "xapp-product",
    }


@pytest.fixture
def one_app_config(tmp_path: Path, agents_dir: Path) -> tuple[Path, Path]:
    config = _write_config(
        tmp_path,
        {
            "channels": [
                {"channel_id": "C-TEAM", "eligible_agent_ids": ["product"]},
            ],
            "slack_bindings": [
                {
                    "agent_id": "product",
                    "slack_app_id": "A-PRODUCT",
                    "bot_user_id": "U-BOT-PRODUCT",
                    "enabled": True,
                    "bot_token_env": "PRODUCT_SLACK_BOT_TOKEN",
                    "app_token_env": "PRODUCT_SLACK_APP_TOKEN",
                },
                {
                    "agent_id": "researcher",
                    "slack_app_id": "A-RESEARCHER",
                    "bot_user_id": "U-BOT-RESEARCHER",
                    "enabled": False,
                    "bot_token_env": "RESEARCHER_SLACK_BOT_TOKEN",
                    "app_token_env": "RESEARCHER_SLACK_APP_TOKEN",
                },
                {
                    "agent_id": "developer",
                    "slack_app_id": "A-DEVELOPER",
                    "bot_user_id": "U-BOT-DEVELOPER",
                    "enabled": False,
                    "bot_token_env": "DEVELOPER_SLACK_BOT_TOKEN",
                    "app_token_env": "DEVELOPER_SLACK_APP_TOKEN",
                },
            ],
        },
    )
    return config, agents_dir


@pytest.fixture
def three_app_env() -> dict[str, str]:
    return {
        "SLACK_WORKSPACE_ID": "T-WORKSPACE",
        "SLACK_OWNER_USER_ID": "U-OWNER",
        "PRODUCT_SLACK_BOT_TOKEN": "xoxb-product",
        "PRODUCT_SLACK_APP_TOKEN": "xapp-product",
        "RESEARCHER_SLACK_BOT_TOKEN": "xoxb-researcher",
        "RESEARCHER_SLACK_APP_TOKEN": "xapp-researcher",
        "DEVELOPER_SLACK_BOT_TOKEN": "xoxb-developer",
        "DEVELOPER_SLACK_APP_TOKEN": "xapp-developer",
    }


@pytest.fixture
def three_app_config(tmp_path: Path, agents_dir: Path) -> tuple[Path, Path]:
    config = _write_config(
        tmp_path,
        {
            "channels": [
                {
                    "channel_id": "C-TEAM",
                    "eligible_agent_ids": ["product", "researcher", "developer"],
                },
            ],
            "slack_bindings": [
                {
                    "agent_id": "product",
                    "slack_app_id": "A-PRODUCT",
                    "bot_user_id": "U-BOT-PRODUCT",
                    "enabled": True,
                    "bot_token_env": "PRODUCT_SLACK_BOT_TOKEN",
                    "app_token_env": "PRODUCT_SLACK_APP_TOKEN",
                },
                {
                    "agent_id": "researcher",
                    "slack_app_id": "A-RESEARCHER",
                    "bot_user_id": "U-BOT-RESEARCHER",
                    "enabled": True,
                    "bot_token_env": "RESEARCHER_SLACK_BOT_TOKEN",
                    "app_token_env": "RESEARCHER_SLACK_APP_TOKEN",
                },
                {
                    "agent_id": "developer",
                    "slack_app_id": "A-DEVELOPER",
                    "bot_user_id": "U-BOT-DEVELOPER",
                    "enabled": True,
                    "bot_token_env": "DEVELOPER_SLACK_BOT_TOKEN",
                    "app_token_env": "DEVELOPER_SLACK_APP_TOKEN",
                },
            ],
        },
    )
    return config, agents_dir