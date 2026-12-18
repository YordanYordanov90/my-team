from __future__ import annotations

import json
import threading
from contextlib import contextmanager
from pathlib import Path

from fastapi.testclient import TestClient

from integrations.dashboard import create_app
from settings import load_dashboard_settings
from storage import DeliveryState, RequestKey, RunStatus, Storage
from tests.dashboard_frontend import frontend_dist_for_tests


def _dashboard_client(
    tmp_path: Path,
    one_app_env: dict[str, str],
    one_app_config: tuple[Path, Path],
    *,
    db_path: Path | None = None,
) -> tuple[TestClient, dict[str, str], Path]:
    config_path, agents_dir = one_app_config
    env = dict(one_app_env)
    dashboard = load_dashboard_settings(
        env=env, config_path=config_path, agents_dir=agents_dir,
    )
    db = db_path or (tmp_path / "db.sqlite3")
    client = TestClient(
        create_app(
            db,
            dashboard_settings=dashboard,
            frontend_dist=frontend_dist_for_tests(tmp_path),
        )
    )
    return client, env, db


def test_overview_roster_without_slack_tokens(
    tmp_path: Path, one_app_config, agents_dir: Path,
):
    config_path, agents_dir = one_app_config
    env = {
        "SLACK_WORKSPACE_ID": "T-WORKSPACE",
        "SLACK_OWNER_USER_ID": "U-OWNER",
    }
    dashboard = load_dashboard_settings(
        env=env, config_path=config_path, agents_dir=agents_dir,
    )
    client = TestClient(
        create_app(tmp_path / "missing.sqlite3", dashboard_settings=dashboard)
    )
    response = client.get("/api/overview", headers={"Host": "127.0.0.1"})
    assert response.status_code == 200
    body = response.json()
    assert body["storage_available"] is True
    assert len(body["roster"]) >= 3
    assert any(entry["agent_id"] == "product" and entry["enabled"] for entry in body["roster"])


def test_overview_missing_database(tmp_path: Path, one_app_env, one_app_config):
    client, _, _ = _dashboard_client(
        tmp_path, one_app_env, one_app_config, db_path=tmp_path / "absent.sqlite3",
    )
    response = client.get("/api/overview", headers={"Host": "127.0.0.1"})
    body = response.json()
    assert body["recent"] == []
    assert body["active"] is None
    assert body["storage_available"] is True


def test_overview_empty_history(tmp_path: Path, one_app_env, one_app_config):
    client, _env, db = _dashboard_client(tmp_path, one_app_env, one_app_config)
    Storage(db).initialize()
    response = client.get("/api/overview", headers={"Host": "127.0.0.1"})
    body = response.json()
    assert body["recent"] == []
    assert body["today"]["roots_started"] == 0


def test_overview_unavailable_storage(tmp_path: Path, one_app_env, one_app_config):
    db = tmp_path / "broken.sqlite3"
    db.write_text("not-a-database", encoding="utf-8")
    client, _, _ = _dashboard_client(
        tmp_path, one_app_env, one_app_config, db_path=db,
    )
    response = client.get("/api/overview", headers={"Host": "127.0.0.1"})
    body = response.json()
    assert body["storage_available"] is False
    assert body["recent"] == []


def test_overview_excludes_foreign_workspace(
    tmp_path: Path, one_app_env, one_app_config,
):
    client, _env, db = _dashboard_client(tmp_path, one_app_env, one_app_config)
    storage = Storage(db)
    storage.initialize()
    _, run = storage.claim_request(
        RequestKey("T-OTHER", "C", "1.0"),
        agent_id="product",
        binding_agent_id="product",
        channel_id="C",
        thread_ts="1.0",
    )
    storage.finish_run(run.id, status=RunStatus.COMPLETED, answer="hidden", usage={"requests": 1, "total_tokens": 5})
    response = client.get("/api/overview", headers={"Host": "127.0.0.1"})
    body = response.json()
    assert body["recent"] == []
    assert body["today"]["roots_started"] == 0


def test_overview_rejects_invalid_host(tmp_path: Path, one_app_env, one_app_config):
    client, _, _ = _dashboard_client(tmp_path, one_app_env, one_app_config)
    response = client.get("/api/overview", headers={"Host": "evil.test"})
    assert response.status_code == 403


def test_overview_omits_private_fields(tmp_path: Path, one_app_env, one_app_config):
    client, env, db = _dashboard_client(tmp_path, one_app_env, one_app_config)
    storage = Storage(db)
    storage.initialize()
    workspace = env["SLACK_WORKSPACE_ID"]
    _, run = storage.claim_request(
        RequestKey(workspace, "C", "1.0"),
        agent_id="product",
        binding_agent_id="product",
        channel_id="C",
        thread_ts="1.0",
    )
    storage.finish_run(
        run.id,
        status=RunStatus.FAILED,
        answer="owner secret answer",
        failure_summary="Safe summary",
        usage={"requests": 1, "total_tokens": 42},
    )
    storage.update_delivery(
        run.id,
        state=DeliveryState.FAILED,
        error="bot token xoxb-secret",
        permalink="http://not-slack.example/thread",
    )
    response = client.get("/api/overview", headers={"Host": "127.0.0.1"})
    payload = json.dumps(response.json())
    assert "owner secret answer" not in payload
    assert "xoxb-secret" not in payload
    assert "http://not-slack.example" not in payload
    recent = response.json()["recent"][0]
    assert recent["failure_summary"] == "Safe summary"
    assert recent["slack_permalink"] is None
    assert recent["usage"]["total_tokens"] == 42


def test_overview_active_task_with_descendants(
    tmp_path: Path, one_app_env, one_app_config,
):
    client, env, db = _dashboard_client(tmp_path, one_app_env, one_app_config)
    storage = Storage(db)
    storage.initialize()
    workspace = env["SLACK_WORKSPACE_ID"]
    _, root = storage.claim_request(
        RequestKey(workspace, "C", "1.0"),
        agent_id="product",
        binding_agent_id="product",
        channel_id="C",
        thread_ts="1.0",
    )
    storage.create_child_run(
        root_run_id=root.id,
        parent_run_id=root.id,
        agent_id="researcher",
        binding_agent_id="researcher",
        workspace_id=workspace,
        conversation_id="C",
        channel_id="C",
        thread_ts="1.0",
        message_ts="1.1",
    )
    response = client.get("/api/overview", headers={"Host": "127.0.0.1"})
    active = response.json()["active"]
    assert active["root"]["agent_id"] == "product"
    assert len(active["descendants"]) == 1
    assert active["descendants"][0]["agent_id"] == "researcher"


def test_dashboard_readonly_while_writer_active(
    tmp_path: Path, one_app_env, one_app_config,
):
    client, env, db = _dashboard_client(tmp_path, one_app_env, one_app_config)
    storage = Storage(db)
    storage.initialize()
    workspace = env["SLACK_WORKSPACE_ID"]
    done = threading.Event()

    def writer() -> None:
        _, run = storage.claim_request(
            RequestKey(workspace, "C", "9.0"),
            agent_id="product",
            binding_agent_id="product",
            channel_id="C",
            thread_ts="9.0",
        )
        storage.finish_run(run.id, status=RunStatus.COMPLETED, answer="ok")
        done.set()

    thread = threading.Thread(target=writer)
    thread.start()
    response = client.get("/api/overview", headers={"Host": "127.0.0.1"})
    thread.join(timeout=5)
    assert response.status_code == 200
    done.wait(timeout=1)
    assert response.json()["today"]["roots_started"] >= 0


def test_dashboard_overview_uses_readonly_connections(
    tmp_path: Path, one_app_env, one_app_config, monkeypatch,
):
    client, env, db = _dashboard_client(tmp_path, one_app_env, one_app_config)
    storage = Storage(db)
    storage.initialize()
    workspace = env["SLACK_WORKSPACE_ID"]
    _, run = storage.claim_request(
        RequestKey(workspace, "C", "2.0"),
        agent_id="product",
        binding_agent_id="product",
        channel_id="C",
        thread_ts="2.0",
    )
    storage.finish_run(run.id, status=RunStatus.COMPLETED, answer="ok")
    writable_calls: list[bool] = []
    original_connect = Storage.connect

    @contextmanager
    def tracked_connect(self, *, readonly: bool = False):
        writable_calls.append(readonly)
        with original_connect(self, readonly=readonly) as conn:
            yield conn

    monkeypatch.setattr(Storage, "connect", tracked_connect)
    response = client.get("/api/overview", headers={"Host": "127.0.0.1"})
    assert response.status_code == 200
    assert writable_calls
    assert all(flag is True for flag in writable_calls)


def test_spa_index_served_at_root(tmp_path: Path, one_app_env, one_app_config):
    client, _, _ = _dashboard_client(tmp_path, one_app_env, one_app_config)
    response = client.get("/", headers={"Host": "127.0.0.1"})
    assert response.status_code == 200
    assert 'id="root"' in response.text

def test_database_disappears_after_initial_refresh(tmp_path, one_app_env, one_app_config):
    client, _, db = _dashboard_client(tmp_path, one_app_env, one_app_config)
    Storage(db).initialize()
    headers = {"Host": "127.0.0.1"}
    assert client.get("/api/overview", headers=headers).json()["storage_available"]
    backup = db.rename(tmp_path / "offline.sqlite3")
    for route in ("overview", "tasks", "agents", "agents/product", "activity", "usage"):
        response = client.get(f"/api/{route}", headers=headers)
        assert response.json()["storage_available"] is False
    assert not db.exists()
    backup.rename(db)
    assert client.get("/api/overview", headers=headers).json()["storage_available"]
