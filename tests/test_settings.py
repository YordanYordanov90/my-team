from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from settings import ConfigValidationError, load_dashboard_settings, load_settings


def test_one_app_fixture_loads(one_app_env, one_app_config):
    config_path, agents_dir = one_app_config
    settings = load_settings(env=one_app_env, config_path=config_path, agents_dir=agents_dir)
    assert settings.enabled_bindings[0].agent_id == "product"
    assert len(settings.agents) == 3


def test_three_app_fixture_loads(three_app_env, three_app_config):
    config_path, agents_dir = three_app_config
    settings = load_settings(env=three_app_env, config_path=config_path, agents_dir=agents_dir)
    assert len(settings.enabled_bindings) == 3


def test_duplicate_bindings_fail(three_app_env, three_app_config, tmp_path: Path):
    config_path, agents_dir = three_app_config
    data = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    data["slack_bindings"][1]["slack_app_id"] = data["slack_bindings"][0]["slack_app_id"]
    dup_path = tmp_path / "dup.yaml"
    dup_path.write_text(yaml.safe_dump(data), encoding="utf-8")
    with pytest.raises(ConfigValidationError) as exc:
        load_settings(env=three_app_env, config_path=dup_path, agents_dir=agents_dir)
    assert any("Duplicate slack_app_id" in m for m in exc.value.messages)


def test_unknown_channel_role_fails(three_app_env, three_app_config, tmp_path: Path):
    config_path, agents_dir = three_app_config
    data = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    data["channels"][0]["eligible_agent_ids"].append("unknown-role")
    bad_path = tmp_path / "bad-channel.yaml"
    bad_path.write_text(yaml.safe_dump(data), encoding="utf-8")
    with pytest.raises(ConfigValidationError) as exc:
        load_settings(env=three_app_env, config_path=bad_path, agents_dir=agents_dir)
    assert any("unknown agent id" in m for m in exc.value.messages)


def test_malformed_yaml_fails(three_app_env, agents_dir, tmp_path: Path):
    bad_path = tmp_path / "broken.yaml"
    bad_path.write_text("channels:\n  - channel_id: [\n", encoding="utf-8")
    with pytest.raises(ConfigValidationError) as exc:
        load_settings(env=three_app_env, config_path=bad_path, agents_dir=agents_dir)
    assert any("Malformed YAML" in m for m in exc.value.messages)


def test_missing_enabled_token_fails(one_app_env, one_app_config, agents_dir):
    config_path, _ = one_app_config
    env = dict(one_app_env)
    del env["PRODUCT_SLACK_BOT_TOKEN"]
    with pytest.raises(ConfigValidationError) as exc:
        load_settings(env=env, config_path=config_path, agents_dir=agents_dir)
    assert any("PRODUCT_SLACK_BOT_TOKEN" in m for m in exc.value.messages)


def test_model_execution_requires_openai_key(three_app_env, three_app_config, agents_dir):
    config_path, _ = three_app_config
    with pytest.raises(ConfigValidationError) as exc:
        load_settings(
            env=three_app_env,
            config_path=config_path,
            agents_dir=agents_dir,
            model_execution_enabled=True,
        )
    assert any("OPENAI_API_KEY" in m for m in exc.value.messages)


def test_load_settings_makes_no_network_calls(one_app_env, one_app_config, monkeypatch):
    config_path, agents_dir = one_app_config

    def fail_network(*_args, **_kwargs):
        raise AssertionError("settings validation must not use the network")

    monkeypatch.setattr("socket.socket", fail_network)
    load_settings(env=one_app_env, config_path=config_path, agents_dir=agents_dir)


def test_load_dashboard_settings_without_slack_tokens(one_app_config):
    config_path, agents_dir = one_app_config
    env = {
        "SLACK_WORKSPACE_ID": "T-WORKSPACE",
        "SLACK_OWNER_USER_ID": "U-OWNER",
    }
    settings = load_dashboard_settings(
        env=env, config_path=config_path, agents_dir=agents_dir,
    )
    assert settings.workspace_id == "T-WORKSPACE"
    assert "product" in settings.enabled_agent_ids
    assert settings.agents["product"].name == "Product"