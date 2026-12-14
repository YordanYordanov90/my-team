"""Approved repository file reads and git diffs."""

from __future__ import annotations

import asyncio
import os
import subprocess
from pathlib import Path

from settings import AppSettings, RepositoryConfig


class RepositoryError(Exception):
    pass


def _repo_for_alias(settings: AppSettings, alias: str) -> RepositoryConfig:
    for repo in settings.local.repositories:
        if repo.alias == alias:
            return repo
    raise RepositoryError(f"Unknown repository alias {alias!r}")


def _resolve_allowed_path(repo: RepositoryConfig, relative_path: str) -> Path:
    if not relative_path or relative_path.startswith("/"):
        raise RepositoryError("Absolute paths are not allowed")
    if ".." in Path(relative_path).parts:
        raise RepositoryError("Path traversal is not allowed")
    if relative_path not in repo.allowed_files:
        raise RepositoryError(f"File {relative_path!r} is not approved")
    root = Path(repo.root).resolve()
    candidate = (root / relative_path).resolve()
    if not candidate.is_relative_to(root):
        raise RepositoryError("Path escapes repository root")
    if candidate.is_symlink():
        raise RepositoryError("Symlinks are not allowed")
    return candidate


async def read_repo_file(settings: AppSettings, *, alias: str, relative_path: str) -> dict[str, str]:
    repo = _repo_for_alias(settings, alias)
    path = _resolve_allowed_path(repo, relative_path)
    if not path.is_file():
        raise RepositoryError("Not a regular file")
    try:
        data = path.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise RepositoryError("Binary or non-UTF-8 file") from exc
    if len(data) > 100_000:
        data = data[:100_000]
    return {"path": relative_path, "content": data}


async def git_diff_file(
    settings: AppSettings,
    *,
    alias: str,
    relative_path: str,
    timeout_seconds: float = 5.0,
    max_output: int = 50_000,
) -> dict[str, str]:
    repo = _repo_for_alias(settings, alias)
    _resolve_allowed_path(repo, relative_path)
    root = Path(repo.root).resolve()

    def run_git() -> str:
        if not (root / ".git").exists():
            raise RepositoryError("Not a Git repository")
        completed = subprocess.run(
            ["git", "diff", "--", f"./{relative_path}"],
            cwd=root,
            check=False,
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            env={
                "GIT_DIR": str(root / ".git"),
                "GIT_WORK_TREE": str(root),
                "PATH": os.environ.get("PATH", ""),
            },
        )
        if completed.returncode not in (0, 1):
            raise RepositoryError("Git diff failed")
        output = completed.stdout[:max_output]
        return output

    try:
        diff = await asyncio.to_thread(run_git)
    except subprocess.TimeoutExpired as exc:
        raise RepositoryError("Git diff timed out") from exc
    except FileNotFoundError as exc:
        raise RepositoryError("Git is not available") from exc
    return {"path": relative_path, "diff": diff}