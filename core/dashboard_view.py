"""Read-only dashboard view over SQLite runs."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from zoneinfo import ZoneInfo

from core.dashboard_activity import build_overview_activity
from core.dashboard_safe import (
    run_label,
    run_source_kind,
    safe_failure_summary,
    safe_slack_permalink,
    safe_usage_summary,
)
from core.dashboard_schemas import (
    ActiveTask,
    OverviewResponse,
    OverviewRun,
    RosterAgent,
    TodayTotals,
    UsageSummary,
)
from settings import DashboardSettings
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


def build_dashboard_view(
    storage: Storage,
    *,
    workspace_id: str,
    limit: int = 20,
) -> list[RunView]:
    roots = storage.list_recent_root_runs(limit, workspace_id=workspace_id)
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
                slack_permalink=safe_slack_permalink(root.slack_permalink),
                children=children,
            )
        )
    return views


def build_overview(
    storage: Storage | None,
    dashboard: DashboardSettings,
    *,
    storage_available: bool,
    recent_limit: int = 20,
) -> OverviewResponse:
    snapshot_at = datetime.now(UTC).isoformat()
    roster = _build_roster(dashboard)
    if storage is None or not storage_available:
        today = _empty_today_totals()
        return OverviewResponse(
            workspace_id=dashboard.workspace_id,
            snapshot_at=snapshot_at,
            roster=roster,
            active=None,
            recent=[],
            today=today,
            activity=[],
            storage_available=storage_available,
        )

    workspace_id = dashboard.workspace_id
    active = _build_active_task(storage, dashboard, workspace_id)
    recent = [
        _run_to_overview(dashboard, run)
        for run in storage.list_recent_finished_roots(
            workspace_id=workspace_id, limit=recent_limit
        )
    ]
    today = _build_today_totals(storage, workspace_id)
    activity = build_overview_activity(
        storage, dashboard, workspace_id=workspace_id, limit=40
    )
    return OverviewResponse(
        workspace_id=workspace_id,
        snapshot_at=snapshot_at,
        roster=roster,
        active=active,
        recent=recent,
        today=today,
        activity=activity,
        storage_available=True,
    )


def _build_roster(dashboard: DashboardSettings) -> list[RosterAgent]:
    roster: list[RosterAgent] = []
    for agent_id in sorted(dashboard.agents):
        agent = dashboard.agents[agent_id]
        roster.append(
            RosterAgent(
                agent_id=agent_id,
                name=agent.name,
                enabled=agent_id in dashboard.enabled_agent_ids,
            )
        )
    return roster


def _build_active_task(
    storage: Storage,
    dashboard: DashboardSettings,
    workspace_id: str,
) -> ActiveTask | None:
    root = storage.get_active_root_run(workspace_id=workspace_id)
    if root is None:
        return None
    descendants = [
        _run_to_overview(dashboard, run)
        for run in storage.list_runs_for_root(
            workspace_id=workspace_id, root_run_id=root.id
        )
    ]
    return ActiveTask(root=_run_to_overview(dashboard, root), descendants=descendants)


def _run_to_overview(dashboard: DashboardSettings, run: RunRecord) -> OverviewRun:
    usage_raw = safe_usage_summary(run.usage_json)
    usage = None
    if usage_raw:
        usage = UsageSummary(
            requests=usage_raw.get("requests"),
            total_tokens=usage_raw.get("total_tokens"),
        )
    display = dashboard.agent_display_name(run.agent_id)
    return OverviewRun(
        run_id=run.id,
        root_run_id=run.root_run_id,
        parent_run_id=run.parent_run_id,
        label=run_label(agent_display_name=display, run=run),
        agent_id=run.agent_id,
        source=run_source_kind(run),
        status=run.status.value,
        delivery_state=run.delivery_state.value,
        started_at=run.started_at,
        ended_at=run.ended_at,
        failure_summary=safe_failure_summary(run.failure_summary),
        slack_permalink=safe_slack_permalink(run.slack_permalink),
        usage=usage,
    )


def _local_day_bounds() -> tuple[str, str, str]:
    from datetime import timedelta

    local_tz = datetime.now().astimezone().tzinfo
    if isinstance(local_tz, ZoneInfo):
        tz = local_tz
        tz_name = local_tz.key
    else:
        tz = ZoneInfo("UTC")
        tz_name = "UTC"
    now_local = datetime.now(tz)
    start_local = now_local.replace(hour=0, minute=0, second=0, microsecond=0)
    end_local = start_local + timedelta(days=1)
    period_start = start_local.astimezone(UTC).isoformat()
    period_end = end_local.astimezone(UTC).isoformat()
    return tz_name, period_start, period_end


def _empty_today_totals() -> TodayTotals:
    tz_name, period_start, period_end = _local_day_bounds()
    return TodayTotals(
        timezone=tz_name,
        period_start=period_start,
        period_end=period_end,
        roots_started=0,
        roots_finished=0,
        roots_failed_or_interrupted=0,
        total_tokens=None,
        model_requests=None,
        usage_coverage_complete=True,
    )


def _build_today_totals(storage: Storage, workspace_id: str) -> TodayTotals:
    tz_name, period_start, period_end = _local_day_bounds()
    (
        started,
        finished,
        failed,
        tokens,
        requests,
        usage_complete,
    ) = storage.summarize_roots_for_period(
        workspace_id=workspace_id,
        period_start=period_start,
        period_end=period_end,
    )
    return TodayTotals(
        timezone=tz_name,
        period_start=period_start,
        period_end=period_end,
        roots_started=started,
        roots_finished=finished,
        roots_failed_or_interrupted=failed,
        total_tokens=tokens,
        model_requests=requests,
        usage_coverage_complete=usage_complete,
    )


def _children_for_root(storage: Storage, root: RunRecord) -> list[RunRecord]:
    direct = storage.list_child_runs(root.id)
    nested: list[RunRecord] = []
    for child in direct:
        nested.extend(storage.list_child_runs(child.id))
    return direct + nested