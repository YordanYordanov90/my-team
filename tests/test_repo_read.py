from __future__ import annotations

import asyncio
from pathlib import Path

import pytest

from settings import AppSettings, EnvSettings, LocalConfig, RepositoryConfig
from tools.registry import ToolBudget, ToolExecutionContext, ToolRegistry
from tools.repository import RepositoryError, read_repo_file
from tools.setup import register_core_tools


def _settings_with_repo(tmp_path: Path) -> AppSettings:
    root = tmp_path / "repo"
    root.mkdir()
    allowed = root / "docs" / "ok.txt"
    allowed.parent.mkdir(parents=True)
    allowed.write_text("hello", encoding="utf-8")
    secret = root / ".env"
    secret.write_text("SECRET", encoding="utf-8")
    env = EnvSettings()
    return AppSettings(
        env=env,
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


def test_developer_reads_allowed_file(tmp_path: Path):
    settings = _settings_with_repo(tmp_path)
    result = asyncio.run(read_repo_file(settings, alias="main", relative_path="docs/ok.txt"))
    assert result["path"] == "docs/ok.txt"
    assert "hello" in result["content"]


def test_unlisted_file_denied(tmp_path: Path):
    settings = _settings_with_repo(tmp_path)
    with pytest.raises(RepositoryError):
        asyncio.run(read_repo_file(settings, alias="main", relative_path=".env"))


def test_other_role_cannot_invoke(tmp_path: Path):
    settings = _settings_with_repo(tmp_path)
    registry = ToolRegistry()
    register_core_tools(registry, settings)
    ctx = ToolExecutionContext(
        agent_id="product",
        run_id="r1",
        root_run_id="r1",
        channel_task=False,
        budget=ToolBudget(5),
    )
    with pytest.raises(PermissionError):
        asyncio.run(registry.invoke("read_repo_file", ctx, alias="main", relative_path="docs/ok.txt"))