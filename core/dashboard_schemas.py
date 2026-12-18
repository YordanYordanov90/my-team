"""Typed dashboard API responses."""

from __future__ import annotations

from pydantic import BaseModel, Field


class RosterAgent(BaseModel):
    agent_id: str
    name: str
    enabled: bool


class ConfiguredTool(BaseModel):
    tool_id: str
    description: str


class DelegationTarget(BaseModel):
    agent_id: str
    name: str


class AgentProfileSummary(BaseModel):
    agent_id: str
    name: str
    enabled: bool
    configured: bool
    activity: str
    tools: list[ConfiguredTool]
    delegation_targets: list[DelegationTarget]
    tasks_led_total: int
    contributions_total: int


class AgentListResponse(BaseModel):
    workspace_id: str
    snapshot_at: str
    agents: list[AgentProfileSummary]
    storage_available: bool


class OutcomeVolume(BaseModel):
    running: int
    completed: int
    failed: int
    interrupted: int


class AgentParticipation(BaseModel):
    agent_id: str
    name: str
    tasks_led: int
    contributions: int


class UsageDailyBucket(BaseModel):
    date: str
    roots_started: int
    completed: int
    failed: int
    interrupted: int


class UsageReportResponse(BaseModel):
    workspace_id: str
    snapshot_at: str
    timezone: str
    period_start: str
    period_end: str
    date_from: str
    date_to: str
    volume: OutcomeVolume
    finished_total: int
    completion_rate: float | None
    average_finished_duration_seconds: int | None
    total_tokens: int | None
    model_requests: int | None
    usage_coverage_complete: bool
    usage_roots_missing: int
    participation: list[AgentParticipation]
    daily: list[UsageDailyBucket]
    storage_available: bool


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


class AgentDetailResponse(AgentProfileSummary):
    storage_available: bool
    workspace_id: str
    snapshot_at: str
    tasks_led: list[TaskListItem]
    tasks_led_limit: int
    tasks_led_offset: int
    contributions: list[TaskListItem]
    contributions_limit: int
    contributions_offset: int


class TaskRunDetail(OverviewRun):
    duration_seconds: int | None = None


class ActivityItem(BaseModel):
    activity_id: str
    task_id: str
    run_id: str
    agent_id: str
    kind: str
    occurred_at: str
    title: str
    description: str | None = None
    tool_id: str | None = None
    invocation_id: str | None = None
    outcome: str | None = None
    delivery_state: str | None = None
    run_status: str | None = None
    milestones_only: bool = False


class ActivityFeedResponse(BaseModel):
    workspace_id: str
    snapshot_at: str
    items: list[ActivityItem]
    total: int
    limit: int
    offset: int
    storage_available: bool


class TaskDetailResponse(BaseModel):
    workspace_id: str
    snapshot_at: str
    task_id: str
    root_usage: UsageSummary | None = None
    slack_permalink: str | None = None
    runs: list[TaskRunDetail]
    activity: list[ActivityItem] = Field(default_factory=list)
    activity_milestones_only: bool = False


class OverviewResponse(BaseModel):
    workspace_id: str
    snapshot_at: str
    roster: list[RosterAgent]
    active: ActiveTask | None
    recent: list[OverviewRun]
    today: TodayTotals
    activity: list[ActivityItem] = Field(default_factory=list)
    storage_available: bool