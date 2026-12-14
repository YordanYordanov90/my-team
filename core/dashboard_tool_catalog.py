"""Safe tool metadata for dashboard agent profiles (no channel or repo paths)."""

from __future__ import annotations

TOOL_DESCRIPTIONS: dict[str, str] = {
    "read_repo_file": "Read an approved file from a configured repository",
    "git_diff_file": "Show unstaged git diff for an approved file",
    "search_web": "Search the public web for sources",
    "read_web_page": "Read a public web page",
    "delegate_task": "Ask an allowed peer to contribute on a shared task",
}


def describe_tool(tool_id: str) -> str:
    return TOOL_DESCRIPTIONS.get(tool_id, "Configured tool")