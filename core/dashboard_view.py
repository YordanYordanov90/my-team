"""Read-only dashboard view over SQLite runs."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from storage import RunRecord, Storage


@dataclass
class ChildSummary:
    agent_id: str
    status: str
    started_at: str
    ended_at: str | None
    delivery_state: str


@dataclass
class RunView:
    run_id: str
    agent_id: str
    started_at: str
    ended_at: str | None
    status: str
    error: str | None
    delivery_state: str
    usage: dict[str, Any] | None
    slack_permalink: str | None
    children: list[ChildSummary]


def build_dashboard_view(storage: Storage, *, limit: int = 20) -> list[RunView]:
    roots = storage.list_recent_root_runs(limit)
    views: list[RunView] = []
    for root in roots:
        usage = None
        if root.usage_json:
            try:
                usage = json.loads(root.usage_json)
            except json.JSONDecodeError:
                usage = None
        children = [
            ChildSummary(
                agent_id=child.agent_id,
                status=child.status.value,
                started_at=child.started_at,
                ended_at=child.ended_at,
                delivery_state=child.delivery_state.value,
            )
            for child in _children_for_root(storage, root)
        ]
        views.append(
            RunView(
                run_id=root.id,
                agent_id=root.agent_id,
                started_at=root.started_at,
                ended_at=root.ended_at,
                status=root.status.value,
                error=root.failure_summary,
                delivery_state=root.delivery_state.value,
                usage=usage,
                slack_permalink=root.slack_permalink,
                children=children,
            )
        )
    return views


def _children_for_root(storage: Storage, root: RunRecord) -> list[RunRecord]:
    direct = storage.list_child_runs(root.id)
    nested: list[RunRecord] = []
    for child in direct:
        nested.extend(storage.list_child_runs(child.id))
    return direct + nested
