from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from integrations.dashboard import create_app
from settings import load_dashboard_settings
from storage import RequestKey, RunStatus, Storage
from tests.dashboard_frontend import frontend_dist_for_tests


def _client(
    tmp_path: Path,
    one_app_env,
    one_app_config,
    *,
    db_path: Path | None = None,
) -> TestClient:
    config_path, agents_dir = one_app_config
    dashboard = load_dashboard_settings(
        env=one_app_env,
        config_path=config_path,
        agents_dir=agents_dir,
    )
    db = db_path or (tmp_path / "db.sqlite3")
    return TestClient(
        create_app(
            db,
            dashboard_settings=dashboard,
            frontend_dist=frontend_dist_for_tests(tmp_path),
        )
    )


def test_dashboard_serves_react_shell(tmp_path: Path, one_app_env, one_app_config):
    client = _client(tmp_path, one_app_env, one_app_config)
    response = client.get("/", headers={"Host": "127.0.0.1"})
    assert response.status_code == 200
    assert 'id="root"' in response.text
    assert "No runs" not in response.text


def test_dashboard_spa_supports_client_routes(
    tmp_path: Path, one_app_env, one_app_config,
):
    client = _client(tmp_path, one_app_env, one_app_config)
    task_id = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
    response = client.get(
        f"/tasks/{task_id}",
        headers={"Host": "127.0.0.1"},
    )
    assert response.status_code == 200
    assert 'id="root"' in response.text


def test_dashboard_unknown_api_returns_json_error(
    tmp_path: Path, one_app_env, one_app_config,
):
    client = _client(tmp_path, one_app_env, one_app_config)
    response = client.get("/api/unknown-endpoint", headers={"Host": "127.0.0.1"})
    assert response.status_code == 404
    assert response.json()["detail"] == "Not found"


def test_dashboard_task_detail_omits_private_fields(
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
    assert run is not None
    storage.finish_run(
        run.id,
        status=RunStatus.COMPLETED,
        answer="secret<script>payload",
    )
    client = _client(tmp_path, one_app_env, one_app_config, db_path=db)
    response = client.get(
        f"/api/tasks/{run.id}",
        headers={"Host": "127.0.0.1"},
    )
    assert response.status_code == 200
    body = response.json()
    payload = json.dumps(body)
    assert "secret" not in payload
    assert "answer" not in payload


def test_dashboard_frontend_missing_returns_helpful_message(
    tmp_path: Path, one_app_env, one_app_config,
):
    config_path, agents_dir = one_app_config
    dashboard = load_dashboard_settings(
        env=one_app_env,
        config_path=config_path,
        agents_dir=agents_dir,
    )
    missing = tmp_path / "empty-dist"
    missing.mkdir()
    client = TestClient(
        create_app(
            tmp_path / "db.sqlite3",
            dashboard_settings=dashboard,
            frontend_dist=missing,
        )
    )
    response = client.get("/", headers={"Host": "127.0.0.1"})
    assert response.status_code == 503
    assert "npm run build" in response.text