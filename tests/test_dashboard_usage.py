from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

from storage import Storage
from tests.test_dashboard_overview import _dashboard_client
from tests.test_dashboard_tasks import _finish_root


def _local_today() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def test_usage_empty_period(tmp_path: Path, one_app_env, one_app_config):
    client, _, _ = _dashboard_client(tmp_path, one_app_env, one_app_config)
    day = _local_today()
    response = client.get(
        "/api/usage",
        params={"from": day, "to": day},
        headers={"Host": "127.0.0.1"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["volume"]["completed"] == 0
    assert body["finished_total"] == 0
    assert body["completion_rate"] is None
    assert body["participation"] == []


def test_usage_midnight_agreement_with_overview(
    tmp_path: Path, one_app_env, one_app_config,
):
    client, env, db = _dashboard_client(tmp_path, one_app_env, one_app_config)
    storage = Storage(db)
    storage.initialize()
    workspace = env["SLACK_WORKSPACE_ID"]
    now_local = datetime.now()
    yesterday_noon = (now_local - timedelta(days=1)).replace(
        hour=12, minute=0, second=0, microsecond=0
    )
    today_noon = now_local.replace(hour=12, minute=0, second=0, microsecond=0)

    root_yesterday = _finish_root(storage, workspace, 10)
    with storage.connect() as conn:
        conn.execute(
            "UPDATE runs SET started_at = ?, ended_at = ? WHERE id = ?",
            (
                yesterday_noon.astimezone(UTC).isoformat(),
                yesterday_noon.astimezone(UTC).isoformat(),
                root_yesterday,
            ),
        )

    day = _local_today()
    usage = client.get(
        "/api/usage",
        params={"from": day, "to": day},
        headers={"Host": "127.0.0.1"},
    ).json()
    overview = client.get("/api/overview", headers={"Host": "127.0.0.1"}).json()
    assert usage["volume"]["completed"] == 0
    assert overview["today"]["roots_started"] == 0

    root_today = _finish_root(storage, workspace, 11)
    with storage.connect() as conn:
        conn.execute(
            "UPDATE runs SET started_at = ?, ended_at = ?, usage_json = ? WHERE id = ?",
            (
                today_noon.astimezone(UTC).isoformat(),
                today_noon.astimezone(UTC).isoformat(),
                json.dumps({"total_tokens": 40, "requests": 1}),
                root_today,
            ),
        )

    usage = client.get(
        "/api/usage",
        params={"from": day, "to": day},
        headers={"Host": "127.0.0.1"},
    ).json()
    overview = client.get("/api/overview", headers={"Host": "127.0.0.1"}).json()
    volume_total = (
        usage["volume"]["running"]
        + usage["volume"]["completed"]
        + usage["volume"]["failed"]
        + usage["volume"]["interrupted"]
    )
    assert volume_total == overview["today"]["roots_started"] == 1
    assert usage["total_tokens"] == overview["today"]["total_tokens"] == 40
    assert usage["timezone"] == overview["today"]["timezone"]


def test_usage_nested_delegation_participation_and_missing_usage(
    tmp_path: Path, one_app_env, one_app_config,
):
    client, env, db = _dashboard_client(tmp_path, one_app_env, one_app_config)
    storage = Storage(db)
    storage.initialize()
    workspace = env["SLACK_WORKSPACE_ID"]

    root_id = _finish_root(storage, workspace, 1, agent_id="product")
    storage.create_child_run(
        root_run_id=root_id,
        parent_run_id=root_id,
        agent_id="researcher",
        binding_agent_id="researcher",
        workspace_id=workspace,
        conversation_id="C-MAIN",
        channel_id="C-MAIN",
        thread_ts="1.0",
        message_ts="1.1",
    )
    with storage.connect() as conn:
        conn.execute(
            "UPDATE runs SET usage_json = ? WHERE id = ?",
            (json.dumps({"total_tokens": 120, "requests": 2}), root_id),
        )

    day = _local_today()
    body = client.get(
        "/api/usage",
        params={"from": day, "to": day},
        headers={"Host": "127.0.0.1"},
    ).json()
    participation = {row["agent_id"]: row for row in body["participation"]}
    assert participation["product"]["tasks_led"] == 1
    assert participation["researcher"]["contributions"] == 1
    assert body["total_tokens"] == 120
    assert body["model_requests"] == 2
    assert body["finished_total"] == 1
    assert body["completion_rate"] == 1.0
    assert body["usage_roots_missing"] == 0

    root_no_usage = _finish_root(storage, workspace, 2)
    with storage.connect() as conn:
        conn.execute(
            "UPDATE runs SET usage_json = NULL WHERE id = ?",
            (root_no_usage,),
        )
    body = client.get(
        "/api/usage",
        params={"from": day, "to": day},
        headers={"Host": "127.0.0.1"},
    ).json()
    assert body["volume"]["completed"] == 2
    assert body["usage_roots_missing"] == 1
    assert body["usage_coverage_complete"] is False
    assert body["average_finished_duration_seconds"] is not None

def test_sofia_midnight_and_dst(tmp_path, one_app_env, one_app_config, monkeypatch):
    monkeypatch.setenv("TZ", "Europe/Sofia")
    client, env, db = _dashboard_client(tmp_path, one_app_env, one_app_config)
    storage = Storage(db)
    storage.initialize()
    headers = {"Host": "127.0.0.1"}
    for index, timestamp in enumerate([
        "2026-03-28T21:59:59+00:00",
        "2026-03-28T22:00:00+00:00",
        "2026-03-29T20:59:59+00:00",
        "2026-03-29T21:00:00+00:00",
    ], start=1):
        root = _finish_root(storage, env["SLACK_WORKSPACE_ID"], index)
        with storage.connect() as conn:
            conn.execute("UPDATE runs SET started_at = ? WHERE id = ?", (timestamp, root))
    params = {"from": "2026-03-29", "to": "2026-03-29"}
    usage = client.get("/api/usage", params=params, headers=headers).json()
    tasks = client.get("/api/tasks", params=params, headers=headers).json()
    assert usage["timezone"] == "Europe/Sofia"
    assert usage["period_start"] == "2026-03-28T22:00:00+00:00"
    assert usage["period_end"] == "2026-03-29T21:00:00+00:00"
    assert usage["daily"][0]["roots_started"] == tasks["total"] == 2
    today = client.get("/api/overview", headers=headers).json()["today"]
    default = client.get("/api/usage", headers=headers).json()
    assert today["timezone"] == "Europe/Sofia"
    assert today["period_start"] == default["period_start"]
    assert today["period_end"] == default["period_end"]
