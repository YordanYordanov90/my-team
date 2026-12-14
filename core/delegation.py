"""Bounded delegation between channel agents."""

from __future__ import annotations

import time
from dataclasses import dataclass, field

from pydantic import BaseModel, Field

from settings import AppSettings


class DelegateTaskInput(BaseModel):
    target_role: str
    brief: str
    evidence_refs: list[str] = Field(default_factory=list)
    expected_result: str = ""


@dataclass
class DelegationState:
    root_deadline: float
    max_delegations: int
    max_depth: int
    delegation_count: int = 0
    call_chain: list[str] = field(default_factory=list)


@dataclass
class DelegationResult:
    status: str
    findings: str
    evidence: list[str] = field(default_factory=list)
    limitations: str = ""


def can_delegate(
    settings: AppSettings,
    state: DelegationState,
    caller_agent_id: str,
    target_role: str,
    *,
    channel_task: bool,
) -> str | None:
    if not channel_task:
        return "Delegation is not available in direct messages"
    if time.monotonic() > state.root_deadline:
        return "Task deadline exceeded"
    if state.delegation_count >= state.max_delegations:
        return "Delegation limit reached"
    if target_role == caller_agent_id:
        return "Self-delegation is not allowed"
    if target_role in state.call_chain:
        return "Delegation cycle detected"
    depth = len(state.call_chain)
    if depth >= state.max_depth:
        return "Delegation depth limit reached"
    caller = settings.agents.get(caller_agent_id)
    if caller is None:
        return f"Unknown caller {caller_agent_id!r}"
    if target_role not in caller.allowed_peers:
        return f"Caller may not delegate to {target_role!r}"
    target = settings.agents.get(target_role)
    if target is None:
        return f"Unknown target role {target_role!r}"
    binding = settings.binding_for_agent(target_role)
    if binding is None or not binding.enabled:
        return f"Target role {target_role!r} is not enabled"
    return None


def delegation_denied_message(reason: str) -> DelegationResult:
    return DelegationResult(status="unavailable", findings=reason, limitations=reason)


def record_delegation(state: DelegationState, caller_agent_id: str) -> None:
    state.delegation_count += 1
    state.call_chain.append(caller_agent_id)