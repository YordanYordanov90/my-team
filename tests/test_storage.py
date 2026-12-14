from __future__ import annotations

from pathlib import Path

from storage import RequestDisposition, RequestKey, RunStatus, Storage


def test_claim_and_duplicate(tmp_path: Path):
    storage = Storage(tmp_path / "db.sqlite3")
    storage.initialize()
    key = RequestKey("T", "D1", "1.0")
    disp, run = storage.claim_request(
        key, agent_id="product", binding_agent_id="product", channel_id=None, thread_ts=None
    )
    assert disp == RequestDisposition.CLAIMED
    assert run is not None
    disp2, run2 = storage.claim_request(
        key, agent_id="product", binding_agent_id="product", channel_id=None, thread_ts=None
    )
    assert disp2 == RequestDisposition.DUPLICATE
    assert run2 is None


def test_busy_while_active_root(tmp_path: Path):
    storage = Storage(tmp_path / "db.sqlite3")
    storage.initialize()
    key1 = RequestKey("T", "D1", "1.0")
    key2 = RequestKey("T", "D1", "2.0")
    storage.claim_request(
        key1, agent_id="product", binding_agent_id="product", channel_id=None, thread_ts=None
    )
    disp, run = storage.claim_request(
        key2, agent_id="product", binding_agent_id="product", channel_id=None, thread_ts=None
    )
    assert disp == RequestDisposition.BUSY
    assert run is None


def test_history_bounds(tmp_path: Path):
    storage = Storage(tmp_path / "db.sqlite3")
    storage.initialize()
    for i in range(25):
        storage.save_message(
            workspace_id="T",
            scope_kind="dm",
            scope_id="D1",
            thread_ts=None,
            addressed_app_id="A1",
            author="owner",
            role="user",
            content=f"msg-{i:02d}-" + ("x" * 200),
            message_ts=f"{i}.0",
        )
    history = storage.load_history(
        workspace_id="T",
        scope_kind="dm",
        scope_id="D1",
        thread_ts=None,
        addressed_app_id="A1",
        message_limit=20,
        char_limit=12000,
    )
    assert len(history) <= 20


def test_mark_interrupted_on_restart(tmp_path: Path):
    path = tmp_path / "db.sqlite3"
    storage = Storage(path)
    storage.initialize()
    _, run = storage.claim_request(
        RequestKey("T", "D", "1"),
        agent_id="product",
        binding_agent_id="product",
        channel_id=None,
        thread_ts=None,
    )
    assert run.status == RunStatus.RUNNING
    storage2 = Storage(path)
    storage2.initialize()
    assert storage2.mark_interrupted_runs() == 1
    revived = storage2.get_run(run.id)
    assert revived.status == RunStatus.INTERRUPTED