"""Merge run milestones and progress events into one activity timeline."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime

from core.dashboard_safe import safe_failure_summary
from core.dashboard_schemas import ActivityFeedResponse, ActivityItem
from settings import DashboardSettings
from storage import ProgressEvent, ProgressEventKind, RunRecord, Storage

RUN_STARTED = "run_started"
RUN_FINISHED = "run_finished"

ACTIVITY_KINDS = frozenset(
    {
        RUN_STARTED,
        RUN_FINISHED,
        ProgressEventKind.TOOL_STARTED,
        ProgressEventKind.TOOL_COMPLETED,
        ProgressEventKind.TOOL_FAILED,
        ProgressEventKind.DELIVERY_CHANGED,
    }
)

_KIND_RANK: dict[str, int] = {
    RUN_STARTED: 10,
    ProgressEventKind.TOOL_STARTED: 20,
    ProgressEventKind.TOOL_COMPLETED: 30,
    ProgressEventKind.TOOL_FAILED: 35,
    ProgressEventKind.DELIVERY_CHANGED: 40,
    RUN_FINISHED: 50,
}


@dataclass(frozen=True)
class ActivityQuery:
    limit: int = 50
    offset: int = 0
    agent_id: str | None = None
    task_id: str | None = None
    kind: str | None = None
    root_scan_limit: int = 30


def normalize_activity_query(
    dashboard: DashboardSettings,
    *,
    limit: int,
    offset: int,
    agent: str | None,
    task: str | None,
    kind: str | None,
) -> ActivityQuery | None:
    if limit < 1 or limit > 200 or offset < 0:
        return None
    if agent is not None and agent not in dashboard.agents:
        return None
    if kind is not None and kind not in ACTIVITY_KINDS:
        return None
    trimmed_task = task.strip() if task else None
    if trimmed_task == "":
        trimmed_task = None
    return ActivityQuery(
        limit=limit,
        offset=offset,
        agent_id=agent,
        task_id=trimmed_task,
        kind=kind,
    )


def build_activity_feed(
    storage: Storage | None,
    dashboard: DashboardSettings,
    query: ActivityQuery,
    *,
    storage_available: bool,
) -> ActivityFeedResponse:
    snapshot_at = datetime.now(UTC).isoformat()
    workspace_id = dashboard.workspace_id
    if storage is None or not storage_available:
        return ActivityFeedResponse(
            workspace_id=workspace_id,
            snapshot_at=snapshot_at,
            items=[],
            total=0,
            limit=query.limit,
            offset=query.offset,
            storage_available=storage_available,
        )

    root_ids = _root_ids_for_scan(storage, workspace_id, query)
    items: list[ActivityItem] = []
    for root_id in root_ids:
        items.extend(
            merge_task_activity(
                storage,
                dashboard,
                workspace_id=workspace_id,
                root_run_id=root_id,
            )
        )

    items = _apply_filters(items, query)
    items = sorted(items, key=_sort_key)
    total = len(items)
    # Page from the newest end while retaining timeline order within each page.
    end = max(0, total - query.offset)
    page = items[max(0, end - query.limit) : end]
    return ActivityFeedResponse(
        workspace_id=workspace_id,
        snapshot_at=snapshot_at,
        items=page,
        total=total,
        limit=query.limit,
        offset=query.offset,
        storage_available=True,
    )


def merge_task_activity(
    storage: Storage,
    dashboard: DashboardSettings,
    *,
    workspace_id: str,
    root_run_id: str,
) -> list[ActivityItem]:
    root = storage.get_run(root_run_id)
    if root is None or not root.is_root or root.workspace_id != workspace_id:
        return []
    runs = storage.list_all_runs_for_root(
        workspace_id=workspace_id,
        root_run_id=root_run_id,
    )
    events = storage.list_progress_events_for_root(
        workspace_id=workspace_id,
        root_run_id=root_run_id,
    )
    milestones_only = len(events) == 0
    by_run = {run.id: run for run in runs}
    items: list[ActivityItem] = []
    for run in runs:
        items.append(_run_started_item(dashboard, run, milestones_only=milestones_only))
        if run.ended_at:
            items.append(
                _run_finished_item(dashboard, run, milestones_only=milestones_only)
            )
    for event in events:
        run = by_run.get(event.run_id)
        if run is None:
            continue
        items.append(_event_item(dashboard, run, event, milestones_only=milestones_only))
    return sorted(items, key=_sort_key)


def build_overview_activity(
    storage: Storage,
    dashboard: DashboardSettings,
    *,
    workspace_id: str,
    limit: int = 40,
) -> list[ActivityItem]:
    if limit <= 0:
        return []
    query = ActivityQuery(limit=limit, root_scan_limit=25)
    feed = build_activity_feed(
        storage,
        dashboard,
        query,
        storage_available=True,
    )
    return feed.items


def _root_ids_for_scan(
    storage: Storage,
    workspace_id: str,
    query: ActivityQuery,
) -> list[str]:
    if query.task_id:
        root = storage.get_run(query.task_id)
        if root is None or not root.is_root or root.workspace_id != workspace_id:
            return []
        return [root.id]

    ids: list[str] = []
    active = storage.get_active_root_run(workspace_id=workspace_id)
    if active is not None:
        ids.append(active.id)
    for run in storage.list_recent_finished_roots(
        workspace_id=workspace_id,
        limit=query.root_scan_limit,
    ):
        if run.id not in ids:
            ids.append(run.id)
    return ids


def _apply_filters(items: list[ActivityItem], query: ActivityQuery) -> list[ActivityItem]:
    filtered = items
    if query.agent_id is not None:
        filtered = [item for item in filtered if item.agent_id == query.agent_id]
    if query.kind is not None:
        filtered = [item for item in filtered if item.kind == query.kind]
    return filtered


def _sort_key(item: ActivityItem) -> tuple[str, int, str]:
    return (item.occurred_at, _KIND_RANK.get(item.kind, 99), item.activity_id)


def _run_started_item(
    dashboard: DashboardSettings,
    run: RunRecord,
    *,
    milestones_only: bool,
) -> ActivityItem:
    name = dashboard.agent_display_name(run.agent_id)
    handoff = run.parent_run_id is not None and not run.is_root
    title = f"{name} started contribution" if handoff else f"{name} started task"
    return ActivityItem(
        activity_id=f"run:{run.id}:started",
        task_id=run.root_run_id,
        run_id=run.id,
        agent_id=run.agent_id,
        kind=RUN_STARTED,
        occurred_at=run.started_at,
        title=title,
        milestones_only=milestones_only,
    )


def _run_finished_item(
    dashboard: DashboardSettings,
    run: RunRecord,
    *,
    milestones_only: bool,
) -> ActivityItem:
    name = dashboard.agent_display_name(run.agent_id)
    status = run.status.value
    title = f"{name} finished · {status}"
    detail = safe_failure_summary(run.failure_summary)
    return ActivityItem(
        activity_id=f"run:{run.id}:finished",
        task_id=run.root_run_id,
        run_id=run.id,
        agent_id=run.agent_id,
        kind=RUN_FINISHED,
        occurred_at=run.ended_at or run.started_at,
        title=title,
        description=detail,
        run_status=status,
        milestones_only=milestones_only,
    )


def _event_item(
    dashboard: DashboardSettings,
    run: RunRecord,
    event: ProgressEvent,
    *,
    milestones_only: bool,
) -> ActivityItem:
    name = dashboard.agent_display_name(run.agent_id)
    title, description = _event_copy(name, event)
    return ActivityItem(
        activity_id=f"event:{event.id}",
        task_id=run.root_run_id,
        run_id=run.id,
        agent_id=run.agent_id,
        kind=event.kind.value,
        occurred_at=event.occurred_at,
        title=title,
        description=description,
        tool_id=event.tool_id,
        invocation_id=event.invocation_id,
        outcome=event.outcome,
        delivery_state=event.delivery_state,
        milestones_only=milestones_only,
    )


def _event_copy(agent_name: str, event: ProgressEvent) -> tuple[str, str | None]:
    tool = event.tool_id or "tool"
    if event.kind == ProgressEventKind.TOOL_STARTED:
        return f"{agent_name} · {tool} started", None
    if event.kind == ProgressEventKind.TOOL_COMPLETED:
        outcome = event.outcome or "success"
        return f"{tool} completed", outcome
    if event.kind == ProgressEventKind.TOOL_FAILED:
        outcome = event.outcome or "failed"
        return f"{tool} did not run", outcome
    if event.kind == ProgressEventKind.DELIVERY_CHANGED:
        state = event.delivery_state or "updated"
        detail = event.delivery_error
        return f"Delivery · {state}", detail
    return "Activity update", None