"""Slack Bolt Socket Mode adapter."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from typing import Any, Protocol

from core.execution import ExecutionEngine, IncomingMessage, SlackPoster
from core.routing import is_approved_channel, select_lead_from_mentions
from settings import AppSettings, SlackBinding

logger = logging.getLogger(__name__)


class TokenValidator(Protocol):
    async def validate(self, binding: SlackBinding, bot_token: str) -> tuple[str, str]: ...


class RecordingClient:
    """In-memory Slack client for tests."""

    def __init__(self) -> None:
        self.posts: list[dict[str, Any]] = []

    async def chat_postMessage(self, **kwargs: Any) -> dict[str, Any]:
        self.posts.append(dict(kwargs))
        return {"ok": True, "ts": kwargs.get("ts", "9999.0001")}

    async def chat_getPermalink(self, **kwargs: Any) -> dict[str, Any]:
        return {"ok": True, "permalink": f"https://example.com/{kwargs.get('message_ts')}"}

    async def auth_test(self) -> dict[str, Any]:
        return {"ok": True, "team_id": "T-WORKSPACE", "user_id": "U-BOT"}


class BotPoster(SlackPoster):
    def __init__(self, client: Any) -> None:
        self._client = client

    async def post_message(self, *, channel: str, text: str, thread_ts: str | None = None) -> None:
        kwargs: dict[str, Any] = {"channel": channel, "text": text}
        if thread_ts:
            kwargs["thread_ts"] = thread_ts
        await self._client.chat_postMessage(**kwargs)

    async def get_permalink(self, *, channel: str, message_ts: str) -> str | None:
        resp = await self._client.chat_getPermalink(channel=channel, message_ts=message_ts)
        if resp.get("ok"):
            return resp.get("permalink")
        return None


class FakeTokenValidator:
    def __init__(self, workspace_id: str) -> None:
        self.workspace_id = workspace_id

    async def validate(self, binding: SlackBinding, bot_token: str) -> tuple[str, str]:
        return self.workspace_id, binding.bot_user_id


@dataclass
class SlackBindingRuntime:
    binding: SlackBinding
    client: Any
    poster: BotPoster


def parse_incoming_message(body: dict[str, Any], *, team_id: str) -> IncomingMessage | None:
    event = body.get("event") or {}
    channel_type = event.get("channel_type")
    channel = event.get("channel", "")
    text = event.get("text") or ""
    user = event.get("user") or event.get("user_id")
    if not user:
        return None
    is_dm = channel_type == "im"
    is_channel = channel_type in {"channel", "group"}
    if not is_dm and not is_channel:
        return None
    if event.get("bot_id") or event.get("bot_profile"):
        return None
    subtype = event.get("subtype")
    if subtype and subtype not in {"thread_broadcast"}:
        return None
    return IncomingMessage(
        workspace_id=team_id,
        conversation_id=channel,
        channel_id=None if is_dm else channel,
        user_id=user,
        message_ts=event.get("ts", ""),
        thread_ts=event.get("thread_ts"),
        text=text,
        is_dm=is_dm,
        is_bot=False,
        subtype=subtype,
    )


class SlackService:
    def __init__(
        self,
        settings: AppSettings,
        *,
        engine: ExecutionEngine | None = None,
        validator: TokenValidator | None = None,
        clients: dict[str, Any] | None = None,
        enable_socket_mode: bool = False,
    ) -> None:
        self.settings = settings
        self.engine = engine
        self.validator = validator or FakeTokenValidator(settings.env.slack_workspace_id)
        self._clients = clients or {}
        self._runtimes: list[SlackBindingRuntime] = []
        self._handlers: list[Any] = []
        self._socket_handlers: list[Any] = []
        self._enable_socket_mode = enable_socket_mode
        self._stop = asyncio.Event()

    async def start(self) -> None:
        if self.engine:
            self.engine.startup()
        for binding in self.settings.enabled_bindings:
            bot, app_tok = binding.resolve_tokens()
            if not bot or not app_tok:
                continue
            await self.validator.validate(binding, bot)
            client = self._clients.get(binding.agent_id) or RecordingClient()
            self._clients[binding.agent_id] = client
            runtime = SlackBindingRuntime(binding=binding, client=client, poster=BotPoster(client))
            self._runtimes.append(runtime)
            if self._enable_socket_mode:
                await self._start_socket_mode(runtime, bot, app_tok)
            else:
                self._register_handlers(runtime)

    async def _start_socket_mode(
        self,
        runtime: SlackBindingRuntime,
        bot_token: str,
        app_token: str,
    ) -> None:
        from slack_bolt.adapter.socket_mode.async_handler import AsyncSocketModeHandler
        from slack_bolt.async_app import AsyncApp

        app = AsyncApp(token=bot_token, process_before_response=True)
        binding = runtime.binding

        @app.event("message")
        async def _on_message(body: dict[str, Any]) -> None:
            await self._handle_event(runtime, body, channel_filter="im")

        @app.event("app_mention")
        async def _on_mention(body: dict[str, Any]) -> None:
            await self._handle_event(runtime, body, channel_filter="channel")

        handler = AsyncSocketModeHandler(app, app_token)
        await handler.start_async()
        self._socket_handlers.append(handler)
        logger.info("Socket Mode started for %s", binding.agent_id)

    def _register_handlers(self, runtime: SlackBindingRuntime) -> None:
        binding = runtime.binding

        async def on_dm(body: dict[str, Any], say: Any) -> None:
            await self._handle_event(runtime, body, channel_filter="im")

        async def on_mention(body: dict[str, Any], say: Any) -> None:
            await self._handle_event(runtime, body, channel_filter="channel")

        self._handlers.append((binding.agent_id, on_dm, on_mention))

    async def _handle_event(
        self,
        runtime: SlackBindingRuntime,
        body: dict[str, Any],
        *,
        channel_filter: str,
    ) -> None:
        if self.engine is None:
            return
        team_id = body.get("team_id") or self.settings.env.slack_workspace_id
        message = parse_incoming_message(body, team_id=team_id)
        if message is None:
            return
        if channel_filter == "im" and not message.is_dm:
            return
        if channel_filter == "channel":
            if message.is_dm:
                return
            if message.channel_id and not is_approved_channel(self.settings, message.channel_id):
                return
            lead = select_lead_from_mentions(
                self.settings,
                message.channel_id or "",
                message.text,
            )
            if lead is None:
                return
            if lead.binding.agent_id != runtime.binding.agent_id:
                return
            ack = await self.engine.handle_message(
                runtime.binding,
                message,
                runtime.poster,
                lead_agent_id=lead.agent_id,
            )
        else:
            ack = await self.engine.handle_message(runtime.binding, message, runtime.poster)
        if ack:
            logger.debug("Acknowledged %s", runtime.binding.agent_id)

    async def dispatch_for_tests(
        self,
        agent_id: str,
        body: dict[str, Any],
        *,
        channel_filter: str = "im",
    ) -> None:
        runtime = next(r for r in self._runtimes if r.binding.agent_id == agent_id)
        await self._handle_event(runtime, body, channel_filter=channel_filter)

    async def wait(self) -> None:
        await self._stop.wait()

    async def stop(self) -> None:
        for handler in self._socket_handlers:
            await handler.close_async()
        self._stop.set()

    def client_for(self, agent_id: str) -> Any:
        return self._clients[agent_id]


def dm_event(
    *,
    user_id: str,
    channel_id: str,
    text: str,
    ts: str = "1000.0001",
    team_id: str = "T-WORKSPACE",
) -> dict[str, Any]:
    return {
        "team_id": team_id,
        "event": {
            "type": "message",
            "channel_type": "im",
            "channel": channel_id,
            "user": user_id,
            "text": text,
            "ts": ts,
        },
    }


def mention_event(
    *,
    user_id: str,
    channel_id: str,
    text: str,
    ts: str = "2000.0001",
    thread_ts: str | None = None,
    team_id: str = "T-WORKSPACE",
) -> dict[str, Any]:
    event: dict[str, Any] = {
        "type": "app_mention",
        "channel_type": "channel",
        "channel": channel_id,
        "user": user_id,
        "text": text,
        "ts": ts,
    }
    if thread_ts:
        event["thread_ts"] = thread_ts
    return {"team_id": team_id, "event": event}