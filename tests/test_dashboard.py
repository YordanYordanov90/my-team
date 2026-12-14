from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from integrations.dashboard import create_app
from settings import load_dashboard_settings
from storage import RequestKey, RunStatus, Storage


def test_dashboard_renders_empty(
    tmp_path: Path, one_app_env, one_app_config,
):
    db = tmp_path / "missing.sqlite3"
    config_path, agents_dir = one_app_config
    dashboard = load_dashboard_settings(
        env=one_app_env, config_path=config_path, agents_dir=agents_dir,
    )
    app = create_app(db, dashboard_settings=dashboard)
    client = TestClient(app)
    response = client.get("/", headers={"Host": "127.0.0.1"})
    assert response.status_code == 200
    assert "No runs" in response.text


def test_dashboard_escapes_agent_name(
    tmp_path: Path, one_app_env, one_app_config,
):
    db = tmp_path / "db.sqlite3"
    storage = Storage(db)
    storage.initialize()
    _, run = storage.claim_request(
        RequestKey(one_app_env["SLACK_WORKSPACE_ID"], "C", "1.0"),
        agent_id="<script>",
        binding_agent_id="product",
        channel_id="C",
        thread_ts="1.0",
    )
    storage.finish_run(run.id, status=RunStatus.COMPLETED, answer="ok")
    config_path, agents_dir = one_app_config
    dashboard = load_dashboard_settings(
        env=one_app_env, config_path=config_path, agents_dir=agents_dir,
    )
    app = create_app(db, dashboard_settings=dashboard)
    client = TestClient(app)
    response = client.get("/", headers={"Host": "127.0.0.1"})
    assert "<script>" not in response.text
    assert "&lt;script&gt;" in response.text