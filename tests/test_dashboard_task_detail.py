from __future__ import annotations

import json
from pathlib import Path

from storage import DeliveryState, RequestKey, RunStatus, Storage
from tests.test_dashboard_overview import _dashboard_client


def _claim_channel_root(storage: Storage, workspace: str, message_ts: str) -> str:
    _, root = storage.claim_request(
        RequestKey(workspace, "C", message_ts),
        agent_id="product",
        binding_agent_id="product",
        channel_id="C",
        thread_ts="1.0",
    )
    assert root is not None
    return root.id


def test_solo_dm_task_detail(tmp_path: Path, one_app_env, one_app_config):
    client, env, db = _dashboard_client(tmp_path, one_app_env, one_app_config)
    storage = Storage(db)
    storage.initialize()
    workspace = env["SLACK_WORKSPACE_ID"]
    _, root = storage.claim_request(
        RequestKey(workspace, "D1", "1.0"),
        agent_id="product",
        binding_agent_id="product",
        channel_id=None,
        thread_ts=None,
    )
    assert root is not None
    storage.finish_run(root.id, status=RunStatus.COMPLETED, answer="secret")
    response = client.get(f"/api/tasks/{root.id}", headers={"Host": "127.0.0.1"})
    body = response.json()
    assert response.status_code == 200
    assert len(body["runs"]) == 1
    assert body["runs"][0]["source"] == "dm"
    assert "secret" not in json.dumps(body)


def test_nested_product_researcher_developer(
    tmp_path: Path, one_app_env, one_app_config,
):
    client, env, db = _dashboard_client(tmp_path, one_app_env, one_app_config)
    storage = Storage(db)
    storage.initialize()
    workspace = env["SLACK_WORKSPACE_ID"]
    root_id = _claim_channel_root(storage, workspace, "1.0")
    researcher = storage.create_child_run(
        root_run_id=root_id,
        parent_run_id=root_id,
        agent_id="researcher",
        binding_agent_id="researcher",
        workspace_id=workspace,
        conversation_id="C",
        channel_id="C",
        thread_ts="1.0",
        message_ts="1.1",
    )
    storage.create_child_run(
        root_run_id=root_id,
        parent_run_id=researcher.id,
        agent_id="developer",
        binding_agent_id="developer",
        workspace_id=workspace,
        conversation_id="C",
        channel_id="C",
        thread_ts="1.0",
        message_ts="1.2",
    )
    storage.finish_run(root_id, status=RunStatus.COMPLETED, answer="ok")
    response = client.get(f"/api/tasks/{root_id}", headers={"Host": "127.0.0.1"})
    runs = response.json()["runs"]
    assert [run["agent_id"] for run in runs] == [
        "product",
        "researcher",
        "developer",
    ]


def test_two_direct_contributors(tmp_path: Path, one_app_env, one_app_config):
    client, env, db = _dashboard_client(tmp_path, one_app_env, one_app_config)
    storage = Storage(db)
    storage.initialize()
    workspace = env["SLACK_WORKSPACE_ID"]
    root_id = _claim_channel_root(storage, workspace, "2.0")
    storage.create_child_run(
        root_run_id=root_id,
        parent_run_id=root_id,
        agent_id="researcher",
        binding_agent_id="researcher",
        workspace_id=workspace,
        conversation_id="C",
        channel_id="C",
        thread_ts="1.0",
        message_ts="2.1",
    )
    storage.create_child_run(
        root_run_id=root_id,
        parent_run_id=root_id,
        agent_id="developer",
        binding_agent_id="developer",
        workspace_id=workspace,
        conversation_id="C",
        channel_id="C",
        thread_ts="1.0",
        message_ts="2.2",
    )
    storage.finish_run(root_id, status=RunStatus.COMPLETED, answer="ok")
    response = client.get(f"/api/tasks/{root_id}", headers={"Host": "127.0.0.1"})
    runs = response.json()["runs"]
    assert [run["agent_id"] for run in runs] == [
        "product",
        "researcher",
        "developer",
    ]


def test_interrupted_and_delivery_failed(
    tmp_path: Path, one_app_env, one_app_config,
):
    client, env, db = _dashboard_client(tmp_path, one_app_env, one_app_config)
    storage = Storage(db)
    storage.initialize()
    workspace = env["SLACK_WORKSPACE_ID"]
    root_id = _claim_channel_root(storage, workspace, "3.0")
    storage.mark_interrupted_runs()
    interrupted = client.get(f"/api/tasks/{root_id}", headers={"Host": "127.0.0.1"})
    assert interrupted.json()["runs"][0]["status"] == "interrupted"

    _, completed = storage.claim_request(
        RequestKey(workspace, "C", "4.0"),
        agent_id="product",
        binding_agent_id="product",
        channel_id="C",
        thread_ts="1.0",
    )
    assert completed is not None
    storage.finish_run(
        completed.id,
        status=RunStatus.COMPLETED,
        answer="done",
        usage={"requests": 2, "total_tokens": 99},
    )
    storage.update_delivery(
        completed.id,
        state=DeliveryState.FAILED,
        error="xoxb-token-leak",
        permalink="http://evil.example/x",
    )
    response = client.get(
        f"/api/tasks/{completed.id}",
        headers={"Host": "127.0.0.1"},
    )
    payload = response.json()
    assert payload["runs"][0]["status"] == "completed"
    assert payload["runs"][0]["delivery_state"] == "failed"
    assert payload["slack_permalink"] is None
    assert payload["root_usage"]["total_tokens"] == 99
    assert "xoxb" not in json.dumps(payload)


def test_unknown_and_foreign_task(tmp_path: Path, one_app_env, one_app_config):
    client, _env, db = _dashboard_client(tmp_path, one_app_env, one_app_config)
    storage = Storage(db)
    storage.initialize()
    missing = client.get(
        "/api/tasks/00000000-0000-0000-0000-000000000099",
        headers={"Host": "127.0.0.1"},
    )
    assert missing.status_code == 404

    _, foreign = storage.claim_request(
        RequestKey("T-OTHER", "C", "1.0"),
        agent_id="product",
        binding_agent_id="product",
        channel_id="C",
        thread_ts=None,
    )
    assert foreign is not None
    storage.finish_run(foreign.id, status=RunStatus.COMPLETED, answer="x")
    scoped = client.get(
        f"/api/tasks/{foreign.id}",
        headers={"Host": "127.0.0.1"},
    )
    assert scoped.status_code == 404


def test_valid_slack_link_on_root(tmp_path: Path, one_app_env, one_app_config):
    client, env, db = _dashboard_client(tmp_path, one_app_env, one_app_config)
    storage = Storage(db)
    storage.initialize()
    workspace = env["SLACK_WORKSPACE_ID"]
    root_id = _claim_channel_root(storage, workspace, "5.0")
    storage.finish_run(root_id, status=RunStatus.COMPLETED, answer="ok")
    link = "https://workspace.slack.com/archives/C123/p456"
    storage.update_delivery(root_id, state=DeliveryState.DELIVERED, permalink=link)
    response = client.get(f"/api/tasks/{root_id}", headers={"Host": "127.0.0.1"})
    assert response.json()["slack_permalink"] == link