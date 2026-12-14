"""Typed dashboard API responses."""

from __future__ import annotations

from pydantic import BaseModel, Field


class RosterAgent(BaseModel):
    agent_id: str
    name: str
    enabled: bool


class UsageSummary(BaseModel):
    requests: int | None = None
    total_tokens: int | None = None


class OverviewRun(BaseModel):
    run_id: str
    root_run_id: str
    parent_run_id: str | None
    label: str
    agent_id: str
    source: str
    status: str
    delivery_state: str
    started_at: str
    ended_at: str | None
    failure_summary: str | None
    slack_permalink: str | None
    usage: UsageSummary | None = None


class ActiveTask(BaseModel):
    root: OverviewRun
    descendants: list[OverviewRun] = Field(default_factory=list)


class TodayTotals(BaseModel):
    timezone: str
    period_start: str
    period_end: str
    roots_started: int
    roots_finished: int
    roots_failed_or_interrupted: int
    total_tokens: int | None
    model_requests: int | None
    usage_coverage_complete: bool


class OverviewResponse(BaseModel):
    workspace_id: str
    snapshot_at: str
    roster: list[RosterAgent]
    active: ActiveTask | None
    recent: list[OverviewRun]
    today: TodayTotals
    storage_available: bool


class TaskListItem(OverviewRun):
    participant_agent_ids: list[str] = Field(default_factory=list)


class TaskListResponse(BaseModel):
    workspace_id: str
    snapshot_at: str
    items: list[TaskListItem]
    total: int
    limit: int
    offset: int
    storage_available: bool


class TaskRunDetail(OverviewRun):
    duration_seconds: int | None = None


class TaskDetailResponse(BaseModel):
    workspace_id: str
    snapshot_at: str
    task_id: str
    root_usage: UsageSummary | None = None
    slack_permalink: str | None = None
    runs: list[TaskRunDetail]