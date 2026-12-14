"""Usage and performance reporting for the dashboard API."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from core.dashboard_schemas import (
    AgentParticipation,
    OutcomeVolume,
    UsageDailyBucket,
    UsageReportResponse,
)
from core.dashboard_tasks import _local_date_bounds
from core.dashboard_view import _local_day_bounds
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
        _, period_start, _ = _local_day_bounds()
        local_day = _local_day_label(period_start)
        return UsageReportQuery(date_from=local_day, date_to=local_day)
    if date_from is None:
        date_from = date_to
    if date_to is None:
        date_to = date_from
    if not _valid_day(date_from) or not _valid_day(date_to):
        return None
    if date_from > date_to:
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
    period_start, period_end, timezone = _period_bounds(query.date_from, query.date_to)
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
        timezone=timezone,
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


def _period_bounds(date_from: str, date_to: str) -> tuple[str, str, str]:
    started_min, started_max = _local_date_bounds(date_from, date_to)
    if started_min is None or started_max is None:
        tz_name, period_start, period_end = _local_day_bounds()
        return period_start, period_end, tz_name
    local_tz = datetime.now().astimezone().tzinfo
    tz_name = local_tz.key if isinstance(local_tz, ZoneInfo) else "UTC"
    return started_min, started_max, tz_name


def _daily_buckets(
    storage: Storage,
    *,
    workspace_id: str,
    date_from: str,
    date_to: str,
    timezone: str,
) -> list[UsageDailyBucket]:
    tz = ZoneInfo(timezone) if timezone else ZoneInfo("UTC")
    buckets: list[UsageDailyBucket] = []
    day = _parse_day(date_from, tz)
    end_day = _parse_day(date_to, tz)
    if day is None or end_day is None:
        return buckets
    cursor = day
    while cursor <= end_day:
        label = cursor.strftime("%Y-%m-%d")
        day_start = cursor.astimezone(UTC).isoformat()
        day_end = (cursor + timedelta(days=1)).astimezone(UTC).isoformat()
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


def _local_day_label(period_start_utc: str) -> str:
    local_tz = datetime.now().astimezone().tzinfo
    tz = local_tz if isinstance(local_tz, ZoneInfo) else ZoneInfo("UTC")
    start = datetime.fromisoformat(period_start_utc)
    if start.tzinfo is None:
        start = start.replace(tzinfo=UTC)
    return start.astimezone(tz).strftime("%Y-%m-%d")


def _valid_day(value: str) -> bool:
    local_tz = datetime.now().astimezone().tzinfo
    tz = local_tz if isinstance(local_tz, ZoneInfo) else ZoneInfo("UTC")
    return _parse_day(value, tz) is not None


def _parse_day(value: str, tz: ZoneInfo) -> datetime | None:
    try:
        parts = value.strip().split("-")
        if len(parts) != 3:
            return None
        year, month, day = (int(part) for part in parts)
        return datetime(year, month, day, tzinfo=tz)
    except (ValueError, TypeError):
        return None