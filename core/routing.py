"""Channel mention routing and eligibility."""

from __future__ import annotations

import re
from dataclasses import dataclass

from settings import AppSettings, SlackBinding

MENTION_RE = re.compile(r"<@(U[A-Z0-9_-]+)>")


@dataclass(frozen=True)
class LeadSelection:
    agent_id: str
    binding: SlackBinding


def eligible_bindings_for_channel(settings: AppSettings, channel_id: str) -> dict[str, SlackBinding]:
    channel = next((c for c in settings.local.channels if c.channel_id == channel_id), None)
    if channel is None:
        return {}
    eligible: dict[str, SlackBinding] = {}
    for agent_id in channel.eligible_agent_ids:
        binding = settings.binding_for_agent(agent_id)
        if binding and binding.enabled:
            eligible[agent_id] = binding
    return eligible


def select_lead_from_mentions(
    settings: AppSettings,
    channel_id: str,
    text: str,
) -> LeadSelection | None:
    eligible = eligible_bindings_for_channel(settings, channel_id)
    if not eligible:
        return None
    bot_to_agent = {b.bot_user_id: agent_id for agent_id, b in eligible.items()}
    for bot_user_id in MENTION_RE.findall(text):
        agent_id = bot_to_agent.get(bot_user_id)
        if agent_id:
            return LeadSelection(agent_id=agent_id, binding=eligible[agent_id])
    return None


def is_approved_channel(settings: AppSettings, channel_id: str) -> bool:
    return any(c.channel_id == channel_id for c in settings.local.channels)