"""Paginated task list for the dashboard API."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal

from core.dashboard_activity import merge_task_activity
from core.dashboard_safe import safe_slack_permalink, safe_usage_summary
from core.dashboard_schemas import (
    TaskDetailResponse,
    TaskListItem,
    TaskListResponse,
    TaskRunDetail,
    UsageSummary,
)
from core.dashboard_view import _run_to_overview
from settings import DashboardSettings
from storage import RootTaskFilters, RunRecord, RunStatus, Storage


@dataclass(frozen=True)
class TaskListQuery:
    limit: int = 20
    offset: int = 0
    search: str | None = None
    lead_agent_id: str | None = None
    contributor_agent_id: str | None = None
    source: Literal["dm", "channel"] | None = None
    status: RunStatus | None = None
    started_at_min: str | None = None
    started_at_max: str | None = None


def normalize_task_list_query(
    dashboard: DashboardSettings,
    *,
    limit: int,
    offset: int,
    search: str | None,
    lead: str | None,
    contributor: str | None,
    source: str | None,
    status: str | None,
    date_from: str | None,
    date_to: str | None,
) -> TaskListQuery | None:
    """Return None when any parameter is invalid."""
    if limit < 1 or limit > 100 or offset < 0:
        return None
    known_agents = set(dashboard.agents)
    if lead is not None and lead not in known_agents:
        return None
    if contributor is not None and contributor not in known_agents:
        return None
    if source is not None and source not in ("dm", "channel"):
        return None
    parsed_status: RunStatus | None = None
    if status is not None:
        try:
            parsed_status = RunStatus(status)
        except ValueError:
            return None
    started_min, started_max = _local_date_bounds(date_from, date_to)
    if date_from is not None and started_min is None:
        return None
    if date_to is not None and started_max is None:
        return None
    trimmed_search = search.strip() if search else None
    if trimmed_search == "":
        trimmed_search = None
    return TaskListQuery(
        limit=limit,
        offset=offset,
        search=trimmed_search,
        lead_agent_id=lead,
        contributor_agent_id=contributor,
        source=source,  # type: ignore[arg-type]
        status=parsed_status,
        started_at_min=started_min,
        started_at_max=started_max,
    )


def build_task_list(
    storage: Storage | None,
    dashboard: DashboardSettings,
    query: TaskListQuery,
    *,
    storage_available: bool,
) -> TaskListResponse:
    snapshot_at = datetime.now(UTC).isoformat()
    workspace_id = dashboard.workspace_id
    if storage is None or not storage_available:
        return TaskListResponse(
            workspace_id=workspace_id,
            snapshot_at=snapshot_at,
            items=[],
            total=0,
            limit=query.limit,
            offset=query.offset,
            storage_available=storage_available,
        )

    search_agent_ids = _agent_ids_matching_search(dashboard, query.search)
    filters = RootTaskFilters(
        workspace_id=workspace_id,
        lead_agent_id=query.lead_agent_id,
        contributor_agent_id=query.contributor_agent_id,
        source_kind=query.source,
        status=query.status,
        started_at_min=query.started_at_min,
        started_at_max=query.started_at_max,
        search=query.search,
        search_agent_ids=search_agent_ids,
    )
    total = storage.count_filtered_root_runs(filters)
    roots = storage.list_filtered_root_runs(
        filters,
        limit=query.limit,
        offset=query.offset,
    )
    participants = storage.participant_agent_ids_for_roots(
        workspace_id=workspace_id,
        root_run_ids=[root.id for root in roots],
    )
    items = [
        TaskListItem(
            **_run_to_overview(dashboard, root).model_dump(),
            participant_agent_ids=participants.get(root.id, [root.agent_id]),
        )
        for root in roots
    ]
    return TaskListResponse(
        workspace_id=workspace_id,
        snapshot_at=snapshot_at,
        items=items,
        total=total,
        limit=query.limit,
        offset=query.offset,
        storage_available=True,
    )


def _agent_ids_matching_search(
    dashboard: DashboardSettings,
    search: str | None,
) -> tuple[str, ...]:
    if not search:
        return ()
    needle = search.strip().lower()
    if not needle:
        return ()
    matched: list[str] = []
    for agent_id, agent in dashboard.agents.items():
        if needle in agent_id.lower() or needle in agent.name.lower():
            matched.append(agent_id)
    return tuple(sorted(matched))


def _local_date_bounds(
    date_from: str | None,
    date_to: str | None,
) -> tuple[str | None, str | None]:
    """Inclusive local calendar days as UTC ISO bounds [min, max exclusive)."""
    from datetime import timedelta
    from zoneinfo import ZoneInfo

    if date_from is None and date_to is None:
        return None, None

    local_tz = datetime.now().astimezone().tzinfo
    tz = local_tz if isinstance(local_tz, ZoneInfo) else ZoneInfo("UTC")

    def parse_day(value: str) -> datetime | None:
        try:
            parts = value.strip().split("-")
            if len(parts) != 3:
                return None
            year, month, day = (int(p) for p in parts)
            return datetime(year, month, day, tzinfo=tz)
        except (ValueError, TypeError):
            return None

    started_min: str | None = None
    started_max: str | None = None
    if date_from is not None:
        start = parse_day(date_from)
        if start is None:
            return None, None
        started_min = start.astimezone(UTC).isoformat()
    if date_to is not None:
        end_day = parse_day(date_to)
        if end_day is None:
            return None, None
        started_max = (end_day + timedelta(days=1)).astimezone(UTC).isoformat()
    return started_min, started_max


def build_task_detail(
    storage: Storage | None,
    dashboard: DashboardSettings,
    task_id: str,
    *,
    storage_available: bool,
) -> TaskDetailResponse | None:
    snapshot_at = datetime.now(UTC).isoformat()
    workspace_id = dashboard.workspace_id
    if storage is None or not storage_available:
        return None
    root = storage.get_run(task_id)
    if root is None or not root.is_root or root.workspace_id != workspace_id:
        return None
    records = storage.list_all_runs_for_root(
        workspace_id=workspace_id,
        root_run_id=task_id,
    )
    now = datetime.now(UTC)
    details = [
        _run_to_task_run_detail(dashboard, run, reference=now) for run in records
    ]
    details = flatten_task_runs_depth_first(details, root_id=task_id)
    root_usage_raw = safe_usage_summary(root.usage_json)
    root_usage = None
    if root_usage_raw:
        root_usage = UsageSummary(
            requests=root_usage_raw.get("requests"),
            total_tokens=root_usage_raw.get("total_tokens"),
        )
    activity = merge_task_activity(
        storage,
        dashboard,
        workspace_id=workspace_id,
        root_run_id=task_id,
    )
    milestones_only = all(item.milestones_only for item in activity) if activity else True
    return TaskDetailResponse(
        workspace_id=workspace_id,
        snapshot_at=snapshot_at,
        task_id=task_id,
        root_usage=root_usage,
        slack_permalink=safe_slack_permalink(root.slack_permalink),
        runs=details,
        activity=activity,
        activity_milestones_only=milestones_only,
    )


def flatten_task_runs_depth_first(
    runs: list[TaskRunDetail],
    *,
    root_id: str,
) -> list[TaskRunDetail]:
    """Accessible list order: pre-order tree walk using parent_run_id."""
    by_parent: dict[str | None, list[TaskRunDetail]] = {}
    for run in runs:
        by_parent.setdefault(run.parent_run_id, []).append(run)
    for siblings in by_parent.values():
        siblings.sort(key=lambda item: (item.started_at, item.run_id))

    ordered: list[TaskRunDetail] = []

    def visit(parent_id: str | None) -> None:
        for child in by_parent.get(parent_id, []):
            ordered.append(child)
            visit(child.run_id)

    visit(None)
    if not ordered:
        root_only = next((run for run in runs if run.run_id == root_id), None)
        if root_only is not None:
            return [root_only]
    return ordered


def _run_to_task_run_detail(
    dashboard: DashboardSettings,
    run: RunRecord,
    *,
    reference: datetime,
) -> TaskRunDetail:
    overview = _run_to_overview(dashboard, run)
    usage = overview.usage if run.is_root else None
    return TaskRunDetail(
        **{**overview.model_dump(), "usage": usage},
        duration_seconds=_duration_seconds(run.started_at, run.ended_at, reference=reference),
    )


def _duration_seconds(
    started_at: str,
    ended_at: str | None,
    *,
    reference: datetime,
) -> int | None:
    try:
        start = datetime.fromisoformat(started_at)
        if start.tzinfo is None:
            start = start.replace(tzinfo=UTC)
    except ValueError:
        return None
    if ended_at:
        try:
            end = datetime.fromisoformat(ended_at)
            if end.tzinfo is None:
                end = end.replace(tzinfo=UTC)
        except ValueError:
            return None
    else:
        end = reference
    delta = (end - start).total_seconds()
    if delta < 0:
        return None
    return int(delta)