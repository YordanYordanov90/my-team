"""Usage and performance reporting for the dashboard API."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta

from core.dashboard_dates import local_midnight, local_zone, period_bounds
from core.dashboard_schemas import (
    AgentParticipation,
    OutcomeVolume,
    UsageDailyBucket,
    UsageReportResponse,
)
from settings import DashboardSettings
from storage import RunStatus, Storage


@dataclass(frozen=True)
class UsageReportQuery:
    date_from: str
    date_to: str


def normalize_usage_report_query(
    date_from: str | None,
    date_to: str | None,
) -> UsageReportQuery | None:
    if date_from is None and date_to is None:
        local_day = datetime.now(local_zone()).date().isoformat()
        return UsageReportQuery(date_from=local_day, date_to=local_day)
    if date_from is None:
        date_from = date_to
    if date_to is None:
        date_to = date_from
    try:
        date_from = date.fromisoformat(date_from).isoformat()
        date_to = date.fromisoformat(date_to).isoformat()
    except ValueError:
        return None
    if date_from > date_to or date_to == date.max.isoformat():
        return None
    return UsageReportQuery(date_from=date_from, date_to=date_to)


def build_usage_report(
    storage: Storage | None,
    dashboard: DashboardSettings,
    query: UsageReportQuery,
    *,
    storage_available: bool,
) -> UsageReportResponse:
    snapshot_at = datetime.now(UTC).isoformat()
    workspace_id = dashboard.workspace_id
    timezone, period_start, period_end = period_bounds(
        date.fromisoformat(query.date_from), date.fromisoformat(query.date_to)
    )
    empty_volume = OutcomeVolume(running=0, completed=0, failed=0, interrupted=0)
    if storage is None or not storage_available:
        return UsageReportResponse(
            workspace_id=workspace_id,
            snapshot_at=snapshot_at,
            timezone=timezone,
            period_start=period_start,
            period_end=period_end,
            date_from=query.date_from,
            date_to=query.date_to,
            volume=empty_volume,
            finished_total=0,
            completion_rate=None,
            average_finished_duration_seconds=None,
            total_tokens=None,
            model_requests=None,
            usage_coverage_complete=True,
            usage_roots_missing=0,
            participation=[],
            daily=[],
            storage_available=storage_available,
        )

    volume_counts = storage.roots_by_status_started_in_period(
        workspace_id=workspace_id,
        period_start=period_start,
        period_end=period_end,
    )
    volume = OutcomeVolume(
        running=volume_counts[RunStatus.RUNNING],
        completed=volume_counts[RunStatus.COMPLETED],
        failed=volume_counts[RunStatus.FAILED],
        interrupted=volume_counts[RunStatus.INTERRUPTED],
    )
    finished_total = volume.completed + volume.failed + volume.interrupted
    completion_rate: float | None = None
    if finished_total > 0:
        completion_rate = round(volume.completed / finished_total, 4)

    (
        _started,
        _finished,
        _failed,
        total_tokens,
        model_requests,
        usage_complete,
    ) = storage.summarize_roots_for_period(
        workspace_id=workspace_id,
        period_start=period_start,
        period_end=period_end,
    )
    usage_missing = storage.roots_missing_usage_started_in_period(
        workspace_id=workspace_id,
        period_start=period_start,
        period_end=period_end,
    )
    avg_duration = storage.average_finished_root_duration_seconds_started_in_period(
        workspace_id=workspace_id,
        period_start=period_start,
        period_end=period_end,
    )
    leads, contributions = storage.participation_started_in_period(
        workspace_id=workspace_id,
        period_start=period_start,
        period_end=period_end,
    )
    agent_ids = sorted(set(leads) | set(contributions) | set(dashboard.agents))
    participation = [
        AgentParticipation(
            agent_id=agent_id,
            name=dashboard.agent_display_name(agent_id),
            tasks_led=leads.get(agent_id, 0),
            contributions=contributions.get(agent_id, 0),
        )
        for agent_id in agent_ids
        if leads.get(agent_id, 0) > 0 or contributions.get(agent_id, 0) > 0
    ]
    daily = _daily_buckets(
        storage,
        workspace_id=workspace_id,
        date_from=query.date_from,
        date_to=query.date_to,
    )

    return UsageReportResponse(
        workspace_id=workspace_id,
        snapshot_at=snapshot_at,
        timezone=timezone,
        period_start=period_start,
        period_end=period_end,
        date_from=query.date_from,
        date_to=query.date_to,
        volume=volume,
        finished_total=finished_total,
        completion_rate=completion_rate,
        average_finished_duration_seconds=avg_duration,
        total_tokens=total_tokens,
        model_requests=model_requests,
        usage_coverage_complete=usage_complete,
        usage_roots_missing=usage_missing,
        participation=participation,
        daily=daily,
        storage_available=True,
    )


def _daily_buckets(
    storage: Storage,
    *,
    workspace_id: str,
    date_from: str,
    date_to: str,
) -> list[UsageDailyBucket]:
    zone = local_zone()
    buckets: list[UsageDailyBucket] = []
    cursor = date.fromisoformat(date_from)
    end_day = date.fromisoformat(date_to)
    while cursor <= end_day:
        label = cursor.isoformat()
        day_start = local_midnight(cursor, zone)
        day_end = local_midnight(cursor + timedelta(days=1), zone)
        counts = storage.roots_by_status_started_in_period(
            workspace_id=workspace_id,
            period_start=day_start,
            period_end=day_end,
        )
        started = sum(counts.values())
        buckets.append(
            UsageDailyBucket(
                date=label,
                roots_started=started,
                completed=counts[RunStatus.COMPLETED],
                failed=counts[RunStatus.FAILED],
                interrupted=counts[RunStatus.INTERRUPTED],
            )
        )
        cursor += timedelta(days=1)
    return buckets
