from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from integrations.dashboard import create_app
from storage import RequestKey, RunStatus, Storage


def test_dashboard_renders_empty(tmp_path: Path, monkeypatch):
    db = tmp_path / "missing.sqlite3"
    monkeypatch.setenv("DATABASE_PATH", str(db))
    monkeypatch.setenv("SLACK_WORKSPACE_ID", "T")
    monkeypatch.setenv("SLACK_OWNER_USER_ID", "U")
    monkeypatch.setenv("PRODUCT_SLACK_BOT_TOKEN", "xoxb")
    monkeypatch.setenv("PRODUCT_SLACK_APP_TOKEN", "xapp")
    app = create_app(db)
    client = TestClient(app)
    response = client.get("/", headers={"Host": "127.0.0.1"})
    assert response.status_code == 200
    assert "No runs" in response.text


def test_dashboard_escapes_agent_name(tmp_path: Path, monkeypatch):
    db = tmp_path / "db.sqlite3"
    storage = Storage(db)
    storage.initialize()
    _, run = storage.claim_request(
        RequestKey("T", "C", "1.0"),
        agent_id="<script>",
        binding_agent_id="product",
        channel_id="C",
        thread_ts="1.0",
    )
    storage.finish_run(run.id, status=RunStatus.COMPLETED, answer="ok")
    monkeypatch.setenv("SLACK_WORKSPACE_ID", "T")
    monkeypatch.setenv("SLACK_OWNER_USER_ID", "U")
    monkeypatch.setenv("PRODUCT_SLACK_BOT_TOKEN", "xoxb")
    monkeypatch.setenv("PRODUCT_SLACK_APP_TOKEN", "xapp")
    app = create_app(db)
    client = TestClient(app)
    response = client.get("/", headers={"Host": "127.0.0.1"})
    assert "<script>" not in response.text
    assert "&lt;script&gt;" in response.text