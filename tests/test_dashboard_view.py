from __future__ import annotations

from pathlib import Path

from core.dashboard_view import build_dashboard_view
from storage import DeliveryState, RunStatus, Storage


def test_dashboard_lists_root_runs(tmp_path: Path):
    storage = Storage(tmp_path / "db.sqlite3")
    storage.initialize()
    _, run = storage.claim_request(
        __import__("storage").RequestKey("T", "C", "1.0"),
        agent_id="product",
        binding_agent_id="product",
        channel_id="C",
        thread_ts="1.0",
    )
    storage.finish_run(
        run.id,
        status=RunStatus.COMPLETED,
        answer="Done",
        usage={"requests": 1, "total_tokens": 10},
    )
    storage.update_delivery(
        run.id,
        state=DeliveryState.DELIVERED,
        permalink="https://workspace.slack.com/archives/C123/p123",
    )
    views = build_dashboard_view(storage, workspace_id="T")
    assert views[0].agent_id == "product"
    assert views[0].usage["total_tokens"] == 10
    assert views[0].slack_permalink is not None


def test_empty_database(tmp_path: Path):
    storage = Storage(tmp_path / "db.sqlite3")
    storage.initialize()
    assert build_dashboard_view(storage, workspace_id="T") == []