from __future__ import annotations

import json
from pathlib import Path

from core.dashboard_activity import merge_task_activity
from settings import load_dashboard_settings
from storage import (
    ProgressEventKind,
    RequestKey,
    RunStatus,
    Storage,
)
from tests.test_dashboard_overview import _dashboard_client


def _seed_task_with_tool_events(storage: Storage, workspace: str) -> str:
    _, root = storage.claim_request(
        RequestKey(workspace, "D1", "1.0"),
        agent_id="product",
        binding_agent_id="product",
        channel_id=None,
        thread_ts=None,
    )
    assert root is not None
    inv = "inv-1"
    storage.insert_progress_event(
        run_id=root.id,
        root_run_id=root.id,
        kind=ProgressEventKind.TOOL_STARTED,
        occurred_at=root.started_at,
        tool_id="search_web",
        invocation_id=inv,
    )
    storage.insert_progress_event(
        run_id=root.id,
        root_run_id=root.id,
        kind=ProgressEventKind.TOOL_COMPLETED,
        occurred_at=root.started_at,
        tool_id="search_web",
        invocation_id=inv,
        outcome="success",
    )
    storage.finish_run(
        root.id,
        status=RunStatus.COMPLETED,
        answer="private answer",
    )
    return root.id


def test_task_activity_sequence_matches_detail_api(
    tmp_path: Path, one_app_env, one_app_config,
):
    client, env, db = _dashboard_client(tmp_path, one_app_env, one_app_config)
    storage = Storage(db)
    storage.initialize()
    workspace = env["SLACK_WORKSPACE_ID"]
    root_id = _seed_task_with_tool_events(storage, workspace)

    detail = client.get(f"/api/tasks/{root_id}", headers={"Host": "127.0.0.1"}).json()
    feed = client.get(
        f"/api/activity?task={root_id}&limit=100",
        headers={"Host": "127.0.0.1"},
    ).json()
    assert detail["activity"] == feed["items"]
    kinds = [item["kind"] for item in detail["activity"]]
    assert kinds.index("run_started") < kinds.index("tool_started")
    assert kinds.index("tool_started") < kinds.index("tool_completed")
    assert kinds.index("tool_completed") < kinds.index("run_finished")
    assert "private answer" not in json.dumps(detail)


def test_pre_migration_milestones_only(tmp_path: Path, one_app_env, one_app_config):
    client, env, db = _dashboard_client(tmp_path, one_app_env, one_app_config)
    storage = Storage(db)
    storage.initialize()
    workspace = env["SLACK_WORKSPACE_ID"]
    _, root = storage.claim_request(
        RequestKey(workspace, "D1", "2.0"),
        agent_id="product",
        binding_agent_id="product",
        channel_id=None,
        thread_ts=None,
    )
    assert root is not None
    storage.finish_run(root.id, status=RunStatus.COMPLETED)
    detail = client.get(f"/api/tasks/{root.id}", headers={"Host": "127.0.0.1"}).json()
    assert detail["activity_milestones_only"] is True
    assert {item["kind"] for item in detail["activity"]} <= {"run_started", "run_finished"}


def test_equal_timestamps_stable_order(
    tmp_path: Path, one_app_env, one_app_config, agents_dir,
):
    config_path, _ = one_app_config
    _, _, db = _dashboard_client(tmp_path, one_app_env, one_app_config)
    storage = Storage(db)
    storage.initialize()
    dashboard = load_dashboard_settings(config_path=config_path, agents_dir=agents_dir)
    workspace = dashboard.workspace_id
    when = "2025-06-01T12:00:00+00:00"
    _, root = storage.claim_request(
        RequestKey(workspace, "D1", "3.0"),
        agent_id="product",
        binding_agent_id="product",
        channel_id=None,
        thread_ts=None,
    )
    assert root is not None
    storage.finish_run(root.id, status=RunStatus.COMPLETED)
    storage.insert_progress_event(
        run_id=root.id,
        root_run_id=root.id,
        kind=ProgressEventKind.TOOL_STARTED,
        tool_id="search_web",
        invocation_id="a",
        occurred_at=when,
    )
    storage.insert_progress_event(
        run_id=root.id,
        root_run_id=root.id,
        kind=ProgressEventKind.TOOL_COMPLETED,
        tool_id="search_web",
        invocation_id="a",
        outcome="success",
        occurred_at=when,
    )
    items = merge_task_activity(
        storage,
        dashboard,
        workspace_id=workspace,
        root_run_id=root.id,
    )
    ranks = [item.kind for item in items]
    assert ranks.index("tool_started") < ranks.index("tool_completed")


def test_interrupted_tool_shows_started_without_completion(
    tmp_path: Path, one_app_env, one_app_config, agents_dir,
):
    config_path, _ = one_app_config
    _, _, db = _dashboard_client(tmp_path, one_app_env, one_app_config)
    storage = Storage(db)
    storage.initialize()
    dashboard = load_dashboard_settings(config_path=config_path, agents_dir=agents_dir)
    workspace = dashboard.workspace_id
    _, root = storage.claim_request(
        RequestKey(workspace, "D1", "4.0"),
        agent_id="product",
        binding_agent_id="product",
        channel_id=None,
        thread_ts=None,
    )
    assert root is not None
    storage.insert_progress_event(
        run_id=root.id,
        root_run_id=root.id,
        kind=ProgressEventKind.TOOL_STARTED,
        tool_id="read_web_page",
        invocation_id="orphan",
    )
    items = merge_task_activity(
        storage,
        dashboard,
        workspace_id=workspace,
        root_run_id=root.id,
    )
    kinds = [item.kind for item in items]
    assert kinds.count("tool_started") == 1
    assert "tool_completed" not in kinds
    assert "tool_failed" not in kinds


def test_overview_includes_same_task_slice(tmp_path: Path, one_app_env, one_app_config):
    client, env, db = _dashboard_client(tmp_path, one_app_env, one_app_config)
    storage = Storage(db)
    storage.initialize()
    root_id = _seed_task_with_tool_events(storage, env["SLACK_WORKSPACE_ID"])
    overview = client.get("/api/overview", headers={"Host": "127.0.0.1"}).json()
    detail = client.get(f"/api/tasks/{root_id}", headers={"Host": "127.0.0.1"}).json()
    overview_for_task = [item for item in overview["activity"] if item["task_id"] == root_id]
    assert overview_for_task == detail["activity"]

def test_activity_pages_from_latest_without_reversing_timeline(
    tmp_path, one_app_env, one_app_config,
):
    client, env, db = _dashboard_client(tmp_path, one_app_env, one_app_config)
    storage = Storage(db)
    storage.initialize()
    headers = {"Host": "127.0.0.1"}
    root = _seed_task_with_tool_events(storage, env["SLACK_WORKSPACE_ID"])
    for index in range(100):
        storage.insert_progress_event(
            run_id=root, root_run_id=root, kind=ProgressEventKind.TOOL_STARTED,
            tool_id="search_web", invocation_id=str(index),
        )

    def page(offset):
        return client.get(
            "/api/activity", headers=headers, params={"offset": offset, "limit": 100},
        ).json()["items"]

    timeline = client.get(f"/api/tasks/{root}", headers=headers).json()["activity"]
    assert len(timeline) == 104
    assert page(0) == timeline[-100:]
    assert page(100) == timeline[:4]
    assert page(200) == []
    assert client.get("/api/overview", headers=headers).json()["activity"] == timeline[-40:]
