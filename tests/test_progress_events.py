from __future__ import annotations

import asyncio
import sqlite3
from pathlib import Path
from unittest.mock import patch

import pytest

from core.progress import ProgressRecorder
from settings import AppSettings, EnvSettings, LocalConfig, RepositoryConfig
from storage import (
    DeliveryState,
    ProgressEventKind,
    RequestKey,
    RunStatus,
    Storage,
)
from tools.registry import ToolBudget, ToolExecutionContext, ToolRegistry
from tools.repository import read_repo_file
from tools.setup import register_core_tools


def _v1_database(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.executescript(
        """
        CREATE TABLE requests (
            workspace_id TEXT NOT NULL,
            conversation_id TEXT NOT NULL,
            message_ts TEXT NOT NULL,
            disposition TEXT NOT NULL,
            run_id TEXT,
            created_at TEXT NOT NULL,
            PRIMARY KEY (workspace_id, conversation_id, message_ts)
        );
        CREATE TABLE runs (
            id TEXT PRIMARY KEY,
            root_run_id TEXT NOT NULL,
            parent_run_id TEXT,
            agent_id TEXT NOT NULL,
            binding_agent_id TEXT NOT NULL,
            workspace_id TEXT NOT NULL,
            conversation_id TEXT NOT NULL,
            channel_id TEXT,
            thread_ts TEXT,
            message_ts TEXT NOT NULL,
            status TEXT NOT NULL,
            started_at TEXT NOT NULL,
            ended_at TEXT,
            failure_summary TEXT,
            answer TEXT,
            delivery_state TEXT NOT NULL,
            delivery_error TEXT,
            usage_json TEXT,
            slack_permalink TEXT,
            is_root INTEGER NOT NULL
        );
        CREATE TABLE messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            workspace_id TEXT NOT NULL,
            scope_kind TEXT NOT NULL,
            scope_id TEXT NOT NULL,
            thread_ts TEXT,
            addressed_app_id TEXT,
            author TEXT NOT NULL,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            message_ts TEXT,
            created_at TEXT NOT NULL
        );
        PRAGMA user_version = 1;
        """
    )
    conn.execute(
        """
        INSERT INTO runs (
            id, root_run_id, parent_run_id, agent_id, binding_agent_id,
            workspace_id, conversation_id, channel_id, thread_ts, message_ts,
            status, started_at, ended_at, failure_summary, answer,
            delivery_state, delivery_error, usage_json, slack_permalink, is_root
        ) VALUES (?, ?, NULL, ?, ?, ?, ?, NULL, NULL, ?, ?, ?, NULL, NULL, NULL, ?, NULL, NULL, NULL, 1)
        """,
        (
            "root-1",
            "root-1",
            "product",
            "product",
            "T",
            "C",
            "1.0",
            RunStatus.COMPLETED,
            "2025-01-01T00:00:00+00:00",
            DeliveryState.DELIVERED,
        ),
    )
    conn.commit()
    conn.close()


def test_read_v1_progress_without_migrating(tmp_path: Path) -> None:
    path = tmp_path / "legacy.sqlite3"
    _v1_database(path)
    storage = Storage(path)
    before = path.read_bytes()
    assert storage.list_progress_events_for_root(workspace_id="T", root_run_id="root-1") == []
    assert path.read_bytes() == before


def test_migration_from_v1_preserves_runs(tmp_path: Path) -> None:
    path = tmp_path / "legacy.sqlite3"
    _v1_database(path)
    storage = Storage(path)
    storage.initialize()
    run = storage.get_run("root-1")
    assert run is not None
    assert run.status == RunStatus.COMPLETED
    with storage.connect(readonly=True) as conn:
        tables = {
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            ).fetchall()
        }
        version = conn.execute("PRAGMA user_version").fetchone()[0]
    assert "progress_events" in tables
    assert version == 2


def test_tool_invoke_records_start_and_completion(tmp_path: Path) -> None:
    root = tmp_path / "repo"
    root.mkdir()
    allowed = root / "docs" / "ok.txt"
    allowed.parent.mkdir(parents=True)
    allowed.write_text("hello", encoding="utf-8")
    settings = AppSettings(
        env=EnvSettings(),
        agents={},
        local=LocalConfig(
            repositories=[
                RepositoryConfig(
                    alias="main",
                    root=str(root),
                    allowed_files=["docs/ok.txt"],
                )
            ]
        ),
        database_path=tmp_path / "db.sqlite3",
    )
    storage = Storage(settings.database_path)
    storage.initialize()
    _, run = storage.claim_request(
        RequestKey("T", "D", "1"),
        agent_id="developer",
        binding_agent_id="developer",
        channel_id=None,
        thread_ts=None,
    )
    assert run is not None

    registry = ToolRegistry()

    async def read_file(ctx: ToolExecutionContext, alias: str, relative_path: str):
        return await read_repo_file(settings, alias=alias, relative_path=relative_path)

    registry.register(
        "read_repo_file",
        description="read",
        allowed_agents={"developer"},
        handler=read_file,
    )
    ctx = ToolExecutionContext(
        agent_id="developer",
        run_id=run.id,
        root_run_id=run.id,
        channel_task=False,
        budget=ToolBudget(5),
        progress=ProgressRecorder(storage),
    )
    asyncio.run(
        registry.invoke(
            "read_repo_file",
            ctx,
            alias="main",
            relative_path="docs/ok.txt",
        )
    )
    events = storage.list_progress_events_for_root(
        workspace_id="T", root_run_id=run.id
    )
    kinds = [event.kind for event in events]
    assert kinds == [ProgressEventKind.TOOL_STARTED, ProgressEventKind.TOOL_COMPLETED]
    assert all(event.tool_id == "read_repo_file" for event in events)
    assert events[0].invocation_id == events[1].invocation_id
    assert events[1].outcome == "success"
    for event in events:
        assert event.outcome is None or "=" not in (event.outcome or "")
        assert "hello" not in str(event.__dict__)


def test_denied_tool_records_failure_without_start(tmp_path: Path) -> None:
    storage = Storage(tmp_path / "db.sqlite3")
    storage.initialize()
    _, run = storage.claim_request(
        RequestKey("T", "D", "1"),
        agent_id="product",
        binding_agent_id="product",
        channel_id=None,
        thread_ts=None,
    )
    assert run is not None
    registry = ToolRegistry()
    register_core_tools(
        registry,
        AppSettings(env=EnvSettings(), agents={}, local=LocalConfig(), database_path=tmp_path / "x"),
    )
    ctx = ToolExecutionContext(
        agent_id="product",
        run_id=run.id,
        root_run_id=run.id,
        channel_task=False,
        budget=ToolBudget(3),
        progress=ProgressRecorder(storage),
    )
    with pytest.raises(PermissionError):
        asyncio.run(
            registry.invoke(
                "read_repo_file",
                ctx,
                alias="main",
                relative_path="docs/ok.txt",
            )
        )
    events = storage.list_progress_events_for_root(workspace_id="T", root_run_id=run.id)
    assert len(events) == 1
    assert events[0].kind == ProgressEventKind.TOOL_FAILED
    assert events[0].outcome == "permission_denied"


def test_delegate_task_skips_tool_events(tmp_path: Path) -> None:
    storage = Storage(tmp_path / "db.sqlite3")
    storage.initialize()
    _, run = storage.claim_request(
        RequestKey("T", "C", "1"),
        agent_id="product",
        binding_agent_id="product",
        channel_id="CH",
        thread_ts="1.0",
    )
    assert run is not None
    registry = ToolRegistry()

    async def fake_delegate(_input):
        return type("R", (), {"status": "denied", "findings": "", "limitations": "nope"})()

    async def delegate(
        ctx: ToolExecutionContext,
        target_role: str,
        brief: str,
        evidence_refs: list[str] | None = None,
        expected_result: str = "",
    ):
        return await fake_delegate(None)

    registry.register(
        "delegate_task",
        description="delegate",
        allowed_agents={"product"},
        handler=delegate,
    )

    ctx = ToolExecutionContext(
        agent_id="product",
        run_id=run.id,
        root_run_id=run.id,
        channel_task=True,
        budget=ToolBudget(3),
        progress=ProgressRecorder(storage),
        extras={"delegate": fake_delegate},
    )
    asyncio.run(
        registry.invoke(
            "delegate_task",
            ctx,
            target_role="researcher",
            brief="do work",
            expected_result="summary",
            evidence_refs=[],
        )
    )
    assert storage.list_progress_events_for_root(workspace_id="T", root_run_id=run.id) == []


def test_event_write_failure_does_not_block_tool(tmp_path: Path) -> None:
    root = tmp_path / "repo"
    root.mkdir()
    allowed = root / "docs" / "ok.txt"
    allowed.parent.mkdir(parents=True)
    allowed.write_text("secret payload", encoding="utf-8")
    settings = AppSettings(
        env=EnvSettings(),
        agents={},
        local=LocalConfig(
            repositories=[
                RepositoryConfig(
                    alias="main",
                    root=str(root),
                    allowed_files=["docs/ok.txt"],
                )
            ]
        ),
        database_path=tmp_path / "db.sqlite3",
    )
    storage = Storage(settings.database_path)
    storage.initialize()
    _, run = storage.claim_request(
        RequestKey("T", "D", "1"),
        agent_id="developer",
        binding_agent_id="developer",
        channel_id=None,
        thread_ts=None,
    )
    assert run is not None
    registry = ToolRegistry()

    async def read_file(ctx: ToolExecutionContext, alias: str, relative_path: str):
        return await read_repo_file(settings, alias=alias, relative_path=relative_path)

    registry.register(
        "read_repo_file",
        description="read",
        allowed_agents={"developer"},
        handler=read_file,
    )
    recorder = ProgressRecorder(storage)
    ctx = ToolExecutionContext(
        agent_id="developer",
        run_id=run.id,
        root_run_id=run.id,
        channel_task=False,
        budget=ToolBudget(5),
        progress=recorder,
    )
    with patch.object(storage, "insert_progress_event", side_effect=RuntimeError("disk full")):
        result = asyncio.run(
            registry.invoke(
                "read_repo_file",
                ctx,
                alias="main",
                relative_path="docs/ok.txt",
            )
        )
    assert result["content"] == "secret payload"
    assert storage.list_progress_events_for_root(workspace_id="T", root_run_id=run.id) == []


def test_nested_tool_calls_get_distinct_invocation_ids(tmp_path: Path) -> None:
    storage = Storage(tmp_path / "db.sqlite3")
    storage.initialize()
    _, run = storage.claim_request(
        RequestKey("T", "D", "1"),
        agent_id="researcher",
        binding_agent_id="researcher",
        channel_id=None,
        thread_ts=None,
    )
    assert run is not None
    registry = ToolRegistry()
    register_core_tools(
        registry,
        AppSettings(env=EnvSettings(), agents={}, local=LocalConfig(), database_path=tmp_path / "x"),
    )
    ctx = ToolExecutionContext(
        agent_id="researcher",
        run_id=run.id,
        root_run_id=run.id,
        channel_task=False,
        budget=ToolBudget(5),
        progress=ProgressRecorder(storage),
    )
    for _ in range(2):
        with pytest.raises(PermissionError):
            asyncio.run(registry.invoke("read_repo_file", ctx, alias="main", relative_path="x"))
    events = storage.list_progress_events_for_root(workspace_id="T", root_run_id=run.id)
    invocation_ids = [event.invocation_id for event in events if event.invocation_id]
    assert len(invocation_ids) == 2
    assert invocation_ids[0] != invocation_ids[1]