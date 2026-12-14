"""Request handling, background execution, and Slack delivery."""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

from pydantic_ai import RunUsage

from core.delegation import (
    DelegateTaskInput,
    DelegationResult,
    DelegationState,
    can_delegate,
    delegation_denied_message,
)
from core.progress import ProgressRecorder
from core.routing import eligible_bindings_for_channel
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
        self.poster_for: Callable[[str], SlackPoster | None] = lambda _: None

    def _schedule(self, coro) -> None:
        task = asyncio.create_task(coro)
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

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
            thread_ts=_reply_thread(message),
        )
        if disposition == RequestDisposition.DUPLICATE:
            return None
        if disposition == RequestDisposition.BUSY:
            self._schedule(self._post_busy(message, poster))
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
            self._schedule(self._deliver_fixed(run.id, message, poster, reply))
        else:
            reply = ACK_MESSAGE
            self._schedule(self._execute_run(binding, agent_id, run.id, message, poster))
        return reply

    async def _post_busy(self, message: IncomingMessage, poster: SlackPoster) -> None:
        try:
            await poster.post_message(
                channel=message.conversation_id, text=BUSY_MESSAGE, thread_ts=_reply_thread(message),
            )
        except Exception as exc:
            logger.warning("Could not post busy reply (%s)", type(exc).__name__)

    async def _deliver_fixed(
        self,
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
                thread_ts=_reply_thread(message),
            )
            self._record_delivery(run_id, run_id, DeliveryState.DELIVERED)
            storage.update_delivery(run_id, state=DeliveryState.DELIVERED)
        except Exception as exc:
            self._record_delivery(run_id, run_id, DeliveryState.FAILED, type(exc).__name__)
            storage.update_delivery(
                run_id, state=DeliveryState.FAILED, error=type(exc).__name__
            )

    def _record_delivery(
        self,
        run_id: str,
        root_run_id: str,
        state: DeliveryState,
        error: str | None = None,
    ) -> None:
        ProgressRecorder(self.services.storage).delivery_changed(
            run_id=run_id,
            root_run_id=root_run_id,
            state=state,
            error=error,
        )

    async def _execute_run(
        self,
        binding: SlackBinding,
        addressed_agent_id: str,
        run_id: str,
        message: IncomingMessage,
        poster: SlackPoster,
    ) -> None:
        settings = self.services.settings
        storage = self.services.storage
        agent_def = settings.agents[addressed_agent_id]
        scope_kind = "dm" if message.is_dm else "channel"
        thread_ts = _reply_thread(message)
        usage = RunUsage()
        deadline = time.monotonic() + settings.limits.run_deadline_seconds
        state = DelegationState(
            root_deadline=deadline, max_delegations=settings.limits.max_delegations,
            max_depth=settings.limits.max_delegation_depth,
        )
        tool_ctx = self._tool_context(
            (addressed_agent_id,), run_id, run_id, message, state,
            ToolBudget(settings.limits.max_tool_calls), usage,
        )
        try:
            history = storage.load_history(
                workspace_id=message.workspace_id,
                scope_kind=scope_kind,
                scope_id=message.conversation_id,
                thread_ts=thread_ts,
                addressed_app_id=binding.slack_app_id if message.is_dm else None,
                message_limit=settings.limits.history_message_limit,
                char_limit=settings.limits.history_char_limit,
                exclude_message_ts=message.message_ts,
            )
            async with asyncio.timeout(max(0, deadline - time.monotonic())):
                result = await self.services.runtime.run_agent(
                    agent_def, user_prompt=message.text, history=history, usage=usage, tool_ctx=tool_ctx,
                )
            answer = result.text or "I don't have a response right now."
            storage.finish_run(
                run_id,
                status=RunStatus.COMPLETED,
                answer=answer,
                usage=result.usage,
            )
        except Exception as exc:
            storage.interrupt_children(run_id)
            summary = safe_failure_message(exc)
            storage.finish_run(
                run_id,
                status=RunStatus.FAILED,
                failure_summary=summary,
                answer=summary,
                usage={"requests": usage.requests, "total_tokens": usage.total_tokens},
            )
            answer = summary

        try:
            await poster.post_message(
                channel=message.conversation_id,
                text=answer,
                thread_ts=thread_ts,
            )
        except Exception as exc:
            self._record_delivery(run_id, run_id, DeliveryState.FAILED, type(exc).__name__)
            storage.update_delivery(run_id, state=DeliveryState.FAILED, error=type(exc).__name__)
            return

        self._record_delivery(run_id, run_id, DeliveryState.DELIVERED)
        storage.update_delivery(run_id, state=DeliveryState.DELIVERED)
        storage.save_message(
            workspace_id=message.workspace_id,
            scope_kind=scope_kind,
            scope_id=message.conversation_id,
            thread_ts=thread_ts,
            addressed_app_id=binding.slack_app_id if message.is_dm else None,
            author=agent_def.name, role="assistant", content=answer,
        )
        try:
            permalink = await poster.get_permalink(
                channel=message.conversation_id,
                message_ts=thread_ts or message.message_ts,
            )
        except Exception as exc:
            logger.warning("Could not get Slack permalink for %s (%s)", run_id, type(exc).__name__)
        else:
            storage.update_delivery(run_id, state=DeliveryState.DELIVERED, permalink=permalink)

    def _tool_context(
        self, chain: tuple[str, ...], run_id: str, root_id: str, message: IncomingMessage,
        state: DelegationState, budget: ToolBudget, usage: RunUsage,
    ) -> ToolExecutionContext:
        async def delegate(request: DelegateTaskInput) -> DelegationResult:
            return await self._delegate(request, chain, run_id, root_id, message, state, budget, usage)

        settings = self.services.settings
        eligible = eligible_bindings_for_channel(settings, message.channel_id or "")
        peers = tuple(
            peer for peer in settings.agents[chain[-1]].allowed_peers
            if peer in eligible and peer not in chain and self.poster_for(peer) is not None
        )
        return ToolExecutionContext(
            agent_id=chain[-1],
            run_id=run_id,
            root_run_id=root_id,
            channel_task=not message.is_dm,
            budget=budget,
            extras={"delegate": delegate, "peer_ids": peers} if peers else {},
            usage=usage,
            progress=ProgressRecorder(self.services.storage),
        )

    async def _delegate(
        self, request: DelegateTaskInput, chain: tuple[str, ...], parent_id: str,
        root_id: str, message: IncomingMessage, state: DelegationState,
        budget: ToolBudget, usage: RunUsage,
    ) -> DelegationResult:
        settings, storage = self.services.settings, self.services.storage
        target = request.target_role
        reason = can_delegate(
            settings, state, chain[-1], target, channel_task=not message.is_dm, call_chain=chain,
        )
        if reason:
            return delegation_denied_message(reason)
        if target not in eligible_bindings_for_channel(settings, message.channel_id or ""):
            return delegation_denied_message("Target is not eligible in this channel")
        if any(ref not in state.findings for ref in request.evidence_refs):
            return delegation_denied_message("Evidence references must come from this task")
        limits = settings.limits
        if usage.requests >= limits.max_model_responses or usage.total_tokens >= limits.max_total_tokens:
            return delegation_denied_message("Task model budget exhausted")
        poster = self.poster_for(target)
        if poster is None:
            return delegation_denied_message("Target Slack app is unavailable")

        state.delegation_count += 1
        thread_ts = _reply_thread(message)
        child = storage.create_child_run(
            root_run_id=root_id, parent_run_id=parent_id, agent_id=target, binding_agent_id=target,
            workspace_id=message.workspace_id, conversation_id=message.conversation_id,
            channel_id=message.channel_id, thread_ts=thread_ts, message_ts=message.message_ts,
        )
        try:
            await poster.post_message(
                channel=message.conversation_id, thread_ts=thread_ts, text="Working on a contribution…",
            )
        except Exception as exc:
            failure = "Target Slack app could not post to the channel"
            storage.finish_run(child.id, status=RunStatus.FAILED, failure_summary=failure)
            self._record_delivery(child.id, root_id, DeliveryState.FAILED, type(exc).__name__)
            storage.update_delivery(child.id, state=DeliveryState.FAILED, error=type(exc).__name__)
            return delegation_denied_message(failure)

        before_requests, before_tokens = usage.requests, usage.total_tokens
        evidence = "\n".join(state.findings[ref] for ref in dict.fromkeys(request.evidence_refs))
        prompt = (
            f"Task brief: {request.brief[:8000]}\nExpected result: {request.expected_result[:2000]}"
            f"\nPrior task evidence:\n{evidence[:limits.history_char_limit]}"
        )
        try:
            result = await self.services.runtime.run_agent(
                settings.agents[target], user_prompt=prompt, history=[], usage=usage,
                tool_ctx=self._tool_context(
                    (*chain, target), child.id, root_id, message, state, budget, usage,
                ),
            )
            outcome = DelegationResult("completed", result.text, [child.id])
            state.findings[child.id] = result.text
        except Exception as exc:
            outcome = delegation_denied_message(safe_failure_message(exc))
        storage.finish_run(
            child.id, status=RunStatus.COMPLETED if outcome.status == "completed" else RunStatus.FAILED,
            answer=outcome.findings, failure_summary=outcome.limitations or None,
            usage={"requests": usage.requests - before_requests, "total_tokens": usage.total_tokens - before_tokens},
        )
        try:
            await poster.post_message(
                channel=message.conversation_id, thread_ts=thread_ts, text=outcome.findings,
            )
        except Exception as exc:
            self._record_delivery(child.id, root_id, DeliveryState.FAILED, type(exc).__name__)
            storage.update_delivery(child.id, state=DeliveryState.FAILED, error=type(exc).__name__)
        else:
            self._record_delivery(child.id, root_id, DeliveryState.DELIVERED)
            storage.update_delivery(child.id, state=DeliveryState.DELIVERED)
            if outcome.status == "completed":
                storage.save_message(
                    workspace_id=message.workspace_id, scope_kind="channel",
                    scope_id=message.conversation_id, thread_ts=thread_ts, addressed_app_id=None,
                    author=settings.agents[target].name, role="assistant", content=outcome.findings,
                )
        return outcome


def _reply_thread(message: IncomingMessage) -> str | None:
    return message.thread_ts if message.is_dm else (message.thread_ts or message.message_ts)
