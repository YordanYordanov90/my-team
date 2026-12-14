"""Approved repository file reads and git diffs."""

from __future__ import annotations

import asyncio
import codecs
import os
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
    candidate = Path(repo.root).resolve()
    for part in Path(relative_path).parts:
        if part == ".env" or part.startswith(".env.") or part in {".git", ".aws", ".ssh"}:
            raise RepositoryError("Secret and configuration paths are not allowed")
        candidate /= part
        if candidate.is_symlink():
            raise RepositoryError("Symlinks are not allowed")
    if not candidate.is_file():
        raise RepositoryError("Not a regular file")
    return candidate


async def read_repo_file(settings: AppSettings, *, alias: str, relative_path: str) -> dict[str, str]:
    repo = _repo_for_alias(settings, alias)
    path = _resolve_allowed_path(repo, relative_path)
    try:
        with path.open("rb") as file:
            raw = file.read(100_001)
        if b"\0" in raw:
            raise RepositoryError("Binary or non-UTF-8 file")
        data = codecs.getincrementaldecoder("utf-8")().decode(raw[:100_000], final=len(raw) <= 100_000)
    except UnicodeDecodeError as exc:
        raise RepositoryError("Binary or non-UTF-8 file") from exc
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

    if not (root / ".git").exists():
        raise RepositoryError("Not a Git repository")
    try:
        proc = await asyncio.create_subprocess_exec(
            "git", "--no-pager", "--literal-pathspecs", "-c", "core.fsmonitor=false",
            "diff", "--no-ext-diff", "--no-textconv", "--no-color", "--ignore-submodules=all",
            "--", relative_path,
            cwd=root,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
            env={
                "GIT_CONFIG_NOSYSTEM": "1",
                "GIT_CONFIG_GLOBAL": os.devnull,
                "PATH": os.environ.get("PATH", ""),
            },
        )
    except FileNotFoundError as exc:
        raise RepositoryError("Git is not available") from exc
    try:
        async with asyncio.timeout(timeout_seconds):
            output = bytearray()
            while len(output) <= max_output:
                chunk = await proc.stdout.read(min(8192, max_output + 1 - len(output)))
                if not chunk:
                    break
                output.extend(chunk)
            if len(output) <= max_output and await proc.wait() not in (0, 1):
                raise RepositoryError("Git diff failed")
    except TimeoutError as exc:
        raise RepositoryError("Git diff timed out") from exc
    finally:
        if proc.returncode is None:
            try:
                proc.kill()
            except ProcessLookupError:
                pass
            await proc.communicate()
    return {"path": relative_path, "diff": output[:max_output].decode("utf-8", errors="replace")}
