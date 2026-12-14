"""Request handling, background execution, and Slack delivery."""

from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass
from typing import Protocol

from pydantic_ai import RunUsage

from core.delegation import DelegationState
from core.runtime import AgentRuntime, safe_failure_message
from settings import AppSettings, SlackBinding
from storage import (
    DeliveryState,
    RequestDisposition,
    RequestKey,
    RunStatus,
    Storage,
)
from tools.registry import ToolBudget, ToolExecutionContext, ToolRegistry

logger = logging.getLogger(__name__)

ACK_MESSAGE = "Working on your request…"
BUSY_MESSAGE = "I'm busy with another task. Send a new message when I'm free."
FIXED_ACK_MESSAGE_TASK02 = "Thanks — I received your message."


@dataclass(frozen=True)
class IncomingMessage:
    workspace_id: str
    conversation_id: str
    channel_id: str | None
    user_id: str
    message_ts: str
    thread_ts: str | None
    text: str
    is_dm: bool
    is_bot: bool
    subtype: str | None


class SlackPoster(Protocol):
    async def post_message(
        self,
        *,
        channel: str,
        text: str,
        thread_ts: str | None = None,
    ) -> None: ...

    async def get_permalink(self, *, channel: str, message_ts: str) -> str | None: ...


@dataclass
class ExecutionServices:
    settings: AppSettings
    storage: Storage
    runtime: AgentRuntime
    registry: ToolRegistry
    fixed_reply_only: bool = False


class ExecutionEngine:
    def __init__(self, services: ExecutionServices) -> None:
        self.services = services
        self._tasks: set[asyncio.Task[None]] = set()

    def startup(self) -> None:
        count = self.services.storage.mark_interrupted_runs()
        if count:
            logger.info("Marked %s interrupted root runs", count)

    async def handle_message(
        self,
        binding: SlackBinding,
        message: IncomingMessage,
        poster: SlackPoster,
        *,
        lead_agent_id: str | None = None,
    ) -> str | None:
        settings = self.services.settings
        if message.is_bot or message.subtype:
            return None
        if message.workspace_id != settings.env.slack_workspace_id:
            return None
        if message.user_id != settings.env.slack_owner_user_id:
            return None
        if not message.is_dm and message.channel_id is None:
            return None

        agent_id = lead_agent_id or binding.agent_id
        agent_def = settings.agents[agent_id]
        key = RequestKey(
            workspace_id=message.workspace_id,
            conversation_id=message.conversation_id,
            message_ts=message.message_ts,
        )
        disposition, run = self.services.storage.claim_request(
            key,
            agent_id=agent_id,
            binding_agent_id=binding.agent_id,
            channel_id=message.channel_id,
            thread_ts=message.thread_ts or message.message_ts,
        )
        if disposition == RequestDisposition.DUPLICATE:
            return None
        if disposition == RequestDisposition.BUSY:
            await poster.post_message(
                channel=message.conversation_id,
                text=BUSY_MESSAGE,
                thread_ts=message.thread_ts,
            )
            return BUSY_MESSAGE

        assert run is not None
        self.services.storage.save_message(
            workspace_id=message.workspace_id,
            scope_kind="dm" if message.is_dm else "channel",
            scope_id=message.conversation_id,
            thread_ts=message.thread_ts or (None if message.is_dm else message.message_ts),
            addressed_app_id=binding.slack_app_id if message.is_dm else None,
            author="owner",
            role="user",
            content=message.text,
            message_ts=message.message_ts,
        )

        if self.services.fixed_reply_only:
            reply = FIXED_ACK_MESSAGE_TASK02
            task = asyncio.create_task(
                self._deliver_fixed(binding, run.id, message, poster, reply)
            )
        else:
            reply = ACK_MESSAGE
            task = asyncio.create_task(
                self._execute_run(binding, agent_id, agent_def.id, run.id, message, poster)
            )
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)
        return reply

    async def _deliver_fixed(
        self,
        binding: SlackBinding,
        run_id: str,
        message: IncomingMessage,
        poster: SlackPoster,
        text: str,
    ) -> None:
        storage = self.services.storage
        try:
            storage.finish_run(run_id, status=RunStatus.COMPLETED, answer=text)
            await poster.post_message(
                channel=message.conversation_id,
                text=text,
                thread_ts=message.thread_ts,
            )
            storage.update_delivery(run_id, state=DeliveryState.DELIVERED)
        except Exception as exc:
            storage.update_delivery(
                run_id, state=DeliveryState.FAILED, error=str(exc)[:500]
            )

    async def _execute_run(
        self,
        binding: SlackBinding,
        lead_agent_id: str,
        addressed_agent_id: str,
        run_id: str,
        message: IncomingMessage,
        poster: SlackPoster,
    ) -> None:
        settings = self.services.settings
        storage = self.services.storage
        agent_def = settings.agents[addressed_agent_id]
        scope_kind = "dm" if message.is_dm else "channel"
        thread_ts = message.thread_ts if message.is_dm else (message.thread_ts or message.message_ts)
        history = storage.load_history(
            workspace_id=message.workspace_id,
            scope_kind=scope_kind,
            scope_id=message.conversation_id,
            thread_ts=thread_ts if scope_kind == "channel" else None,
            addressed_app_id=binding.slack_app_id if message.is_dm else None,
            message_limit=settings.limits.history_message_limit,
            char_limit=settings.limits.history_char_limit,
        )
        usage = RunUsage()
        deadline = time.monotonic() + settings.limits.run_deadline_seconds
        tool_ctx = ToolExecutionContext(
            agent_id=addressed_agent_id,
            root_run_id=run_id,
            channel_task=not message.is_dm,
            budget=ToolBudget(max_tool_calls=settings.limits.max_tool_calls),
            extras={
                "delegation_state": DelegationState(
                    root_deadline=deadline,
                    max_delegations=settings.limits.max_delegations,
                    max_depth=settings.limits.max_delegation_depth,
                ),
                "message": message,
                "poster": poster,
                "binding": binding,
                "engine": self,
                "parent_run_id": run_id,
            },
        )
        try:
            result = await self.services.runtime.run_agent(
                agent_def,
                user_prompt=message.text,
                history=history,
                usage=usage,
                tool_ctx=tool_ctx,
            )
            answer = result.text or "I don't have a response right now."
            storage.finish_run(
                run_id,
                status=RunStatus.COMPLETED,
                answer=answer,
                usage=result.usage,
            )
        except Exception as exc:
            summary = safe_failure_message(exc)
            storage.finish_run(
                run_id,
                status=RunStatus.FAILED,
                failure_summary=summary,
                answer=summary,
            )
            answer = summary

        try:
            await poster.post_message(
                channel=message.conversation_id,
                text=answer,
                thread_ts=message.thread_ts or (None if message.is_dm else message.message_ts),
            )
            permalink = await poster.get_permalink(
                channel=message.conversation_id,
                message_ts=message.message_ts,
            )
            storage.update_delivery(
                run_id,
                state=DeliveryState.DELIVERED,
                permalink=permalink,
            )
            storage.save_message(
                workspace_id=message.workspace_id,
                scope_kind=scope_kind,
                scope_id=message.conversation_id,
                thread_ts=thread_ts if scope_kind == "channel" else None,
                addressed_app_id=binding.slack_app_id if message.is_dm else None,
                author=agent_def.name,
                role="assistant",
                content=answer,
            )
        except Exception as exc:
            storage.update_delivery(
                run_id, state=DeliveryState.FAILED, error=str(exc)[:500]
            )