from __future__ import annotations

import json
from pathlib import Path

from storage import RequestDisposition, RequestKey, RunStatus, Storage
from tests.test_dashboard_overview import _dashboard_client


def _finish_root(
    storage: Storage,
    workspace: str,
    index: int,
    *,
    agent_id: str = "product",
    channel_id: str | None = "C-MAIN",
    thread_ts: str | None = "1.0",
    started_at: str | None = None,
) -> str:
    conv = channel_id or f"D{index}"
    disp, run = storage.claim_request(
        RequestKey(workspace, conv, f"{index}.0"),
        agent_id=agent_id,
        binding_agent_id=agent_id,
        channel_id=channel_id,
        thread_ts=thread_ts,
    )
    assert disp.value == "claimed"
    assert run is not None
    storage.finish_run(run.id, status=RunStatus.COMPLETED, answer="ok")
    if started_at:
        with storage.connect() as conn:
            conn.execute(
                "UPDATE runs SET started_at = ?, ended_at = ? WHERE id = ?",
                (started_at, started_at, run.id),
            )
    return run.id


def test_task_list_pagination_and_ordering(
    tmp_path: Path, one_app_env, one_app_config,
):
    client, env, db = _dashboard_client(tmp_path, one_app_env, one_app_config)
    storage = Storage(db)
    storage.initialize()
    workspace = env["SLACK_WORKSPACE_ID"]
    ids: list[str] = []
    for i in range(25):
        same_time = "2026-01-01T10:00:00+00:00"
        ids.append(
            _finish_root(
                storage,
                workspace,
                i,
                started_at=same_time if i < 2 else None,
            )
        )

    page1 = client.get(
        "/api/tasks",
        params={"limit": 20, "offset": 0},
        headers={"Host": "127.0.0.1"},
    )
    assert page1.status_code == 200
    body1 = page1.json()
    assert body1["total"] == 25
    assert len(body1["items"]) == 20
    page2 = client.get(
        "/api/tasks",
        params={"limit": 20, "offset": 20},
        headers={"Host": "127.0.0.1"},
    )
    assert page2.status_code == 200
    body2 = page2.json()
    assert len(body2["items"]) == 5

    all_ids = [item["run_id"] for item in body1["items"]] + [
        item["run_id"] for item in body2["items"]
    ]
    assert len(all_ids) == len(set(all_ids))
    assert set(all_ids) == set(ids)

    first_page_ids = [item["run_id"] for item in body1["items"]]
    if ids[0] in first_page_ids and ids[1] in first_page_ids:
        a = first_page_ids.index(ids[0])
        b = first_page_ids.index(ids[1])
        assert a < b or ids[0] != ids[1]


def test_task_list_excludes_busy_and_duplicate_without_runs(
    tmp_path: Path, one_app_env, one_app_config,
):
    client, env, db = _dashboard_client(tmp_path, one_app_env, one_app_config)
    storage = Storage(db)
    storage.initialize()
    workspace = env["SLACK_WORKSPACE_ID"]
    key = RequestKey(workspace, "D1", "1.0")
    disp, run = storage.claim_request(
        key,
        agent_id="product",
        binding_agent_id="product",
        channel_id=None,
        thread_ts=None,
    )
    assert disp is RequestDisposition.CLAIMED
    assert run is not None
    storage.claim_request(
        key,
        agent_id="product",
        binding_agent_id="product",
        channel_id=None,
        thread_ts=None,
    )
    disp_busy, _ = storage.claim_request(
        RequestKey(workspace, "D1", "2.0"),
        agent_id="product",
        binding_agent_id="product",
        channel_id=None,
        thread_ts=None,
    )
    assert disp_busy == RequestDisposition.BUSY

    response = client.get("/api/tasks", headers={"Host": "127.0.0.1"})
    body = response.json()
    assert body["total"] == 1
    assert body["items"][0]["run_id"] == run.id


def test_task_list_contributor_filter_dedupes_roots(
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
    assert root is not None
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
    storage.create_child_run(
        root_run_id=root.id,
        parent_run_id=root.id,
        agent_id="researcher",
        binding_agent_id="researcher",
        workspace_id=workspace,
        conversation_id="C",
        channel_id="C",
        thread_ts="1.0",
        message_ts="1.2",
    )
    storage.finish_run(root.id, status=RunStatus.COMPLETED, answer="ok")

    response = client.get(
        "/api/tasks",
        params={"contributor": "researcher"},
        headers={"Host": "127.0.0.1"},
    )
    body = response.json()
    assert body["total"] == 1
    participants = body["items"][0]["participant_agent_ids"]
    assert participants.count("researcher") == 1


def test_task_list_two_roots_same_thread(
    tmp_path: Path, one_app_env, one_app_config,
):
    client, env, db = _dashboard_client(tmp_path, one_app_env, one_app_config)
    storage = Storage(db)
    storage.initialize()
    workspace = env["SLACK_WORKSPACE_ID"]
    first = _finish_root(
        storage, workspace, 1, channel_id="C", thread_ts="9.0",
    )
    second = _finish_root(
        storage, workspace, 2, channel_id="C", thread_ts="9.0",
    )
    response = client.get("/api/tasks", headers={"Host": "127.0.0.1"})
    body = response.json()
    assert body["total"] == 2
    returned = {item["run_id"] for item in body["items"]}
    assert returned == {first, second}


def test_task_list_search_and_filters(
    tmp_path: Path, one_app_env, one_app_config,
):
    client, env, db = _dashboard_client(tmp_path, one_app_env, one_app_config)
    storage = Storage(db)
    storage.initialize()
    workspace = env["SLACK_WORKSPACE_ID"]
    dm_id = _finish_root(
        storage, workspace, 10, channel_id=None, thread_ts=None, agent_id="product",
    )
    _finish_root(storage, workspace, 11, agent_id="developer")

    dm_response = client.get(
        "/api/tasks",
        params={"source": "dm", "lead": "product"},
        headers={"Host": "127.0.0.1"},
    )
    assert dm_response.json()["total"] == 1
    assert dm_response.json()["items"][0]["run_id"] == dm_id

    short = dm_id.replace("-", "")[:6].lower()
    search = client.get(
        "/api/tasks",
        params={"q": f"#{short}"},
        headers={"Host": "127.0.0.1"},
    )
    assert search.json()["total"] == 1

    foreign = client.get("/api/tasks", headers={"Host": "evil.test"})
    assert foreign.status_code == 403

    payload = json.dumps(dm_response.json())
    assert "ok" not in payload


def test_task_list_invalid_query(tmp_path: Path, one_app_env, one_app_config):
    client, _, _ = _dashboard_client(tmp_path, one_app_env, one_app_config)
    response = client.get(
        "/api/tasks",
        params={"source": "invalid"},
        headers={"Host": "127.0.0.1"},
    )
    assert response.status_code == 400