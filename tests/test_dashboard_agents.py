from __future__ import annotations

from pathlib import Path

import yaml

from storage import RequestKey, RunStatus, Storage
from tests.test_dashboard_overview import _dashboard_client


def _finish_root(
    storage: Storage,
    workspace: str,
    index: int,
    *,
    agent_id: str = "product",
) -> str:
    disp, run = storage.claim_request(
        RequestKey(workspace, "C-MAIN", f"{index}.0"),
        agent_id=agent_id,
        binding_agent_id=agent_id,
        channel_id="C-MAIN",
        thread_ts=f"{index}.0",
    )
    assert disp.value == "claimed"
    assert run is not None
    storage.finish_run(run.id, status=RunStatus.COMPLETED, answer="ok")
    return run.id


def test_agent_profiles_include_fourth_configured_role(
    tmp_path: Path, one_app_env, one_app_config,
):
    config_path, agents_dir = one_app_config
    fourth = agents_dir / "analyst.yaml"
    fourth.write_text(
        yaml.safe_dump(
            {
                "id": "analyst",
                "name": "Analyst",
                "instructions": "Analyze metrics.",
                "tools": ["search_web"],
                "allowed_peers": [],
            }
        ),
        encoding="utf-8",
    )
    client, env, db = _dashboard_client(tmp_path, one_app_env, (config_path, agents_dir))
    storage = Storage(db)
    storage.initialize()
    workspace = env["SLACK_WORKSPACE_ID"]
    _finish_root(storage, workspace, 1, agent_id="analyst")

    response = client.get("/api/agents", headers={"Host": "127.0.0.1"})
    assert response.status_code == 200
    body = response.json()
    analyst = next(a for a in body["agents"] if a["agent_id"] == "analyst")
    assert analyst["name"] == "Analyst"
    assert analyst["configured"] is True
    assert any(t["tool_id"] == "search_web" for t in analyst["tools"])

    detail = client.get("/api/agents/analyst", headers={"Host": "127.0.0.1"})
    assert detail.status_code == 200
    assert detail.json()["tasks_led_total"] == 1


def test_idle_agent_and_former_contributor(
    tmp_path: Path, one_app_env, one_app_config,
):
    client, env, db = _dashboard_client(tmp_path, one_app_env, one_app_config)
    storage = Storage(db)
    storage.initialize()
    workspace = env["SLACK_WORKSPACE_ID"]
    root_id = _finish_root(storage, workspace, 1, agent_id="product")
    child = storage.create_child_run(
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
    storage.finish_run(child.id, status=RunStatus.COMPLETED, answer="ok")
    storage.finish_run(root_id, status=RunStatus.COMPLETED, answer="ok")

    storage = Storage(db)
    with storage.connect() as conn:
        conn.execute(
            """
            UPDATE runs SET agent_id = 'retired', binding_agent_id = 'retired'
            WHERE id = ?
            """,
            (child.id,),
        )

    response = client.get("/api/agents", headers={"Host": "127.0.0.1"})
    assert response.status_code == 200
    agents = {entry["agent_id"]: entry for entry in response.json()["agents"]}
    assert agents["researcher"]["activity"] == "idle"
    assert agents["researcher"]["enabled"] is False
    assert agents["retired"]["configured"] is False
    assert agents["retired"]["contributions_total"] == 1

    retired_detail = client.get("/api/agents/retired", headers={"Host": "127.0.0.1"})
    assert retired_detail.status_code == 200
    payload = retired_detail.json()
    assert len(payload["contributions"]) == 1
    assert payload["tasks_led_total"] == 0


def test_agent_profiles_exclude_channel_configuration(
    tmp_path: Path, one_app_env, one_app_config,
):
    client, _, _ = _dashboard_client(tmp_path, one_app_env, one_app_config)
    response = client.get("/api/agents/product", headers={"Host": "127.0.0.1"})
    assert response.status_code == 200
    raw = response.text.lower()
    assert "c-team" not in raw
    assert "channel_id" not in raw
    assert "eligible" not in raw