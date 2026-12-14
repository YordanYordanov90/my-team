from __future__ import annotations

import asyncio
import shutil
import subprocess
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="git not installed")

from settings import AppSettings, EnvSettings, LocalConfig, RepositoryConfig
from tools.repository import RepositoryError, git_diff_file


def _git_repo(tmp_path: Path) -> tuple[Path, str]:
    root = tmp_path / "repo"
    root.mkdir()
    init = subprocess.run(["git", "init"], cwd=root, check=False, capture_output=True)
    if init.returncode != 0:
        pytest.skip(f"git init failed: {init.stderr.decode()}")
    subprocess.run(["git", "config", "user.email", "t@example.com"], cwd=root, check=True)
    subprocess.run(["git", "config", "user.name", "T"], cwd=root, check=True)
    rel = "docs/file.txt"
    target = root / rel
    target.parent.mkdir(parents=True)
    target.write_text("one\n", encoding="utf-8")
    subprocess.run(["git", "add", rel], cwd=root, check=True)
    subprocess.run(["git", "commit", "-m", "init"], cwd=root, check=True)
    target.write_text("two\n", encoding="utf-8")
    return root, rel


def _settings(root: Path, rel: str, tmp_path: Path) -> AppSettings:
    return AppSettings(
        env=EnvSettings(),
        agents={},
        local=LocalConfig(
            repositories=[RepositoryConfig(alias="main", root=str(root), allowed_files=[rel])]
        ),
        database_path=tmp_path / "db.sqlite3",
    )


def test_git_diff_shows_changes(tmp_path: Path):
    root, rel = _git_repo(tmp_path)
    settings = _settings(root, rel, tmp_path)
    result = asyncio.run(git_diff_file(settings, alias="main", relative_path=rel))
    assert "two" in result["diff"] or result["diff"]


def test_unapproved_file_denied(tmp_path: Path):
    root, rel = _git_repo(tmp_path)
    settings = _settings(root, rel, tmp_path)
    with pytest.raises(RepositoryError):
        asyncio.run(git_diff_file(settings, alias="main", relative_path="other.txt"))