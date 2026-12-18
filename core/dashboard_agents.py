"""Agent profiles for the dashboard API."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal

from core.dashboard_schemas import (
    AgentDetailResponse,
    AgentListResponse,
    AgentProfileSummary,
    ConfiguredTool,
    DelegationTarget,
    TaskListItem,
)
from core.dashboard_tool_catalog import describe_tool
from core.dashboard_view import _build_active_task, _run_to_overview
from settings import AgentDefinition, DashboardSettings
from storage import RootTaskFilters, Storage

AgentActivity = Literal["leading", "contributing", "idle"]


@dataclass(frozen=True)
class AgentDetailQuery:
    led_limit: int = 20
    led_offset: int = 0
    contribution_limit: int = 20
    contribution_offset: int = 0


def normalize_agent_detail_query(
    *,
    led_limit: int,
    led_offset: int,
    contribution_limit: int,
    contribution_offset: int,
) -> AgentDetailQuery | None:
    for value in (led_limit, led_offset, contribution_limit, contribution_offset):
        if value < 0:
            return None
    if led_limit < 1 or led_limit > 100 or contribution_limit < 1 or contribution_limit > 100:
        return None
    return AgentDetailQuery(
        led_limit=led_limit,
        led_offset=led_offset,
        contribution_limit=contribution_limit,
        contribution_offset=contribution_offset,
    )


def agent_ids_for_dashboard(
    dashboard: DashboardSettings,
    storage: Storage | None,
    *,
    storage_available: bool,
) -> list[str]:
    configured = sorted(dashboard.agents)
    if storage is None or not storage_available:
        return configured
    historical = [
        agent_id
        for agent_id in storage.distinct_agent_ids(workspace_id=dashboard.workspace_id)
        if agent_id not in dashboard.agents
    ]
    return configured + historical


def build_agent_list(
    storage: Storage | None,
    dashboard: DashboardSettings,
    *,
    storage_available: bool,
) -> AgentListResponse:
    snapshot_at = datetime.now(UTC).isoformat()
    workspace_id = dashboard.workspace_id
    agent_ids = agent_ids_for_dashboard(
        dashboard, storage, storage_available=storage_available
    )
    active = None
    if storage is not None and storage_available:
        active = _build_active_task(storage, dashboard, workspace_id)
    agents = [
        _profile_summary(
            dashboard,
            storage,
            agent_id,
            active=active,
            storage_available=storage_available,
        )
        for agent_id in agent_ids
    ]
    return AgentListResponse(
        workspace_id=workspace_id,
        snapshot_at=snapshot_at,
        agents=agents,
        storage_available=storage_available,
    )


def build_agent_detail(
    storage: Storage | None,
    dashboard: DashboardSettings,
    agent_id: str,
    query: AgentDetailQuery,
    *,
    storage_available: bool,
) -> AgentDetailResponse | None:
    snapshot_at = datetime.now(UTC).isoformat()
    workspace_id = dashboard.workspace_id
    known_ids = set(agent_ids_for_dashboard(
        dashboard, storage, storage_available=storage_available
    ))
    if agent_id not in known_ids:
        return None
    active = None
    if storage is not None and storage_available:
        active = _build_active_task(storage, dashboard, workspace_id)
    summary = _profile_summary(
        dashboard,
        storage,
        agent_id,
        active=active,
        storage_available=storage_available,
    )
    tasks_led: list[TaskListItem] = []
    contributions: list[TaskListItem] = []
    if storage is not None and storage_available:
        led_roots = storage.list_filtered_root_runs(
            RootTaskFilters(
                workspace_id=workspace_id,
                lead_agent_id=agent_id,
            ),
            limit=query.led_limit,
            offset=query.led_offset,
        )
        contrib_roots = storage.list_contribution_root_runs(
            workspace_id=workspace_id,
            contributor_agent_id=agent_id,
            limit=query.contribution_limit,
            offset=query.contribution_offset,
        )
        led_ids = [root.id for root in led_roots]
        contrib_ids = [root.id for root in contrib_roots]
        participants = storage.participant_agent_ids_for_roots(
            workspace_id=workspace_id,
            root_run_ids=[*led_ids, *contrib_ids],
        )
        tasks_led = _roots_to_items(dashboard, led_roots, participants)
        contributions = _roots_to_items(dashboard, contrib_roots, participants)

    return AgentDetailResponse(
        storage_available=storage_available,
        **summary.model_dump(),
        tasks_led=tasks_led,
        tasks_led_limit=query.led_limit,
        tasks_led_offset=query.led_offset,
        contributions=contributions,
        contributions_limit=query.contribution_limit,
        contributions_offset=query.contribution_offset,
        snapshot_at=snapshot_at,
        workspace_id=workspace_id,
    )


def _profile_summary(
    dashboard: DashboardSettings,
    storage: Storage | None,
    agent_id: str,
    *,
    active,
    storage_available: bool,
) -> AgentProfileSummary:
    configured = agent_id in dashboard.agents
    definition = dashboard.agents.get(agent_id)
    name = definition.name if definition else agent_id
    enabled = agent_id in dashboard.enabled_agent_ids
    tools, delegation_targets = _configured_capabilities(dashboard, definition)
    tasks_led_total = 0
    contributions_total = 0
    if storage is not None and storage_available:
        workspace_id = dashboard.workspace_id
        tasks_led_total = storage.count_filtered_root_runs(
            RootTaskFilters(workspace_id=workspace_id, lead_agent_id=agent_id)
        )
        contributions_total = storage.count_contribution_root_runs(
            workspace_id=workspace_id,
            contributor_agent_id=agent_id,
        )
    return AgentProfileSummary(
        agent_id=agent_id,
        name=name,
        enabled=enabled,
        configured=configured,
        activity=_agent_activity(agent_id, active),
        tools=tools,
        delegation_targets=delegation_targets,
        tasks_led_total=tasks_led_total,
        contributions_total=contributions_total,
    )


def _configured_capabilities(
    dashboard: DashboardSettings,
    definition: AgentDefinition | None,
) -> tuple[list[ConfiguredTool], list[DelegationTarget]]:
    if definition is None:
        return [], []
    tools = [
        ConfiguredTool(tool_id=tool_id, description=describe_tool(tool_id))
        for tool_id in definition.tools
    ]
    if definition.allowed_peers:
        tools.append(
            ConfiguredTool(
                tool_id="delegate_task",
                description=describe_tool("delegate_task"),
            )
        )
    delegation_targets = [
        DelegationTarget(
            agent_id=peer_id,
            name=dashboard.agent_display_name(peer_id),
        )
        for peer_id in definition.allowed_peers
        if peer_id in dashboard.agents
    ]
    return tools, delegation_targets


def _agent_activity(agent_id: str, active) -> AgentActivity:
    if active is None:
        return "idle"
    if active.root.agent_id == agent_id:
        return "leading"
    if any(run.agent_id == agent_id for run in active.descendants):
        return "contributing"
    return "idle"


def _roots_to_items(
    dashboard: DashboardSettings,
    roots: list,
    participants: dict[str, list[str]],
) -> list[TaskListItem]:
    return [
        TaskListItem(
            **_run_to_overview(dashboard, root).model_dump(),
            participant_agent_ids=participants.get(root.id, [root.agent_id]),
        )
        for root in roots
    ]