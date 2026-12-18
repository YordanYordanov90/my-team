from __future__ import annotations

import asyncio
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from pydantic_ai import RunUsage
from pydantic_ai.messages import ModelResponse, TextPart, ToolCallPart, ToolReturnPart
from pydantic_ai.models.function import FunctionModel

from app_compose import build_execution_stack
from core.runtime import default_model_factory
from integrations.dashboard import create_app
from integrations.slack import RecordingClient, SlackService, dm_event, mention_event
from settings import load_settings
from storage import DeliveryState, RunStatus
from tools.web_read import WebReadError, read_public_page
from tools.web_search import search_openai


@pytest.fixture
def local_settings(three_app_env, three_app_config, monkeypatch, tmp_path):
    config, agents = three_app_config
    monkeypatch.chdir(tmp_path)
    return load_settings(
        env={**three_app_env, "DATABASE_PATH": str(tmp_path / "runs.sqlite3")},
        config_path=config,
        agents_dir=agents,
        model_execution_enabled=False,
    )


async def _finish(engine):
    await asyncio.wait_for(asyncio.gather(*engine._tasks), timeout=3)


async def test_dotenv_only_credentials(three_app_env, three_app_config, monkeypatch, tmp_path):
    config, agents = three_app_config
    monkeypatch.chdir(tmp_path)
    values = {**three_app_env, "OPENAI_API_KEY": "test-key", "MODEL_EXECUTION_ENABLED": "true"}
    for key in values:
        monkeypatch.delenv(key, raising=False)
    (tmp_path / ".env").write_text("".join(f"{key}={value}\n" for key, value in values.items()))
    cfg = load_settings(config_path=config, agents_dir=agents)
    assert cfg.slack_tokens(cfg.enabled_bindings[0]) == ("xoxb-product", "xapp-product")
    model = default_model_factory(cfg, cfg.agents["product"])
    try:
        assert model.client.api_key == "test-key"
        assert model.client.max_retries == 0
    finally:
        await model.client.close()


async def test_socket_mode_uses_all_three_real_client_bindings(local_settings, monkeypatch):
    cfg = local_settings
    storage, _, _, engine = build_execution_stack(cfg)
    connected = []
    closed = []

    class Client(RecordingClient):
        def __init__(self, token, **kwargs):
            super().__init__()
            self.role = token.removeprefix("xoxb-")

        async def auth_test(self):
            return {"team_id": "T-WORKSPACE", "user_id": f"U-BOT-{self.role.upper()}"}

    class App:
        def __init__(self, client, **kwargs):
            self.client = client
            self.listeners = {}

        def event(self, event_type):
            def register(handler):
                self.listeners[event_type] = handler
                return handler
            return register

    class Handler:
        def __init__(self, app, token):
            self.app = app

        async def connect_async(self):
            connected.append(self.app)

        async def close_async(self):
            closed.append(self.app)

    monkeypatch.setattr("slack_sdk.web.async_client.AsyncWebClient", Client)
    monkeypatch.setattr("slack_bolt.async_app.AsyncApp", App)
    monkeypatch.setattr("slack_bolt.adapter.socket_mode.async_handler.AsyncSocketModeHandler", Handler)
    service = SlackService(cfg, engine=engine, enable_socket_mode=True)
    await service.start()
    try:
        assert [app.client.role for app in connected] == ["product", "researcher", "developer"]
        incoming = dm_event(user_id="U-OWNER", channel_id="D-DEVELOPER", text="Hello")
        incoming["api_app_id"] = "A-DEVELOPER"
        await connected[2].listeners["message"](incoming)
        await _finish(engine)
        assert len(connected[2].client.posts) == 1
        assert connected[0].client.posts == []
        assert storage.list_recent_root_runs()[0].delivery_state == DeliveryState.DELIVERED
    finally:
        await service.stop()
    assert closed == connected


async def test_shared_channel_runs_real_delegation_tools(local_settings):
    cfg = local_settings
    storage, _, runtime, engine = build_execution_stack(cfg)
    engine.services.fixed_reply_only = False
    model_tools = {}

    def model_factory(_, agent):
        def respond(messages, info):
            model_tools[agent.id] = {tool.name for tool in info.function_tools}
            if agent.id == "researcher":
                return ModelResponse(parts=[TextPart("Research finding")])
            if agent.id == "developer":
                assert "Research finding" in str(messages[-1])
                return ModelResponse(parts=[TextPart("Developer estimate")])
            returns = [
                part for message in messages for part in message.parts
                if isinstance(part, ToolReturnPart)
            ]
            if not returns:
                return ModelResponse(parts=[
                    ToolCallPart("delegate_task", {"target_role": "researcher", "brief": "Gather evidence"}),
                ])
            if len(returns) == 1:
                result = returns[0].content
                references = result.evidence if hasattr(result, "evidence") else result["evidence"]
                return ModelResponse(parts=[
                    ToolCallPart("delegate_task", {
                        "target_role": "developer", "brief": "Estimate the work",
                        "evidence_refs": references,
                    }),
                ])
            return ModelResponse(parts=[TextPart("Product recommendation")])

        return FunctionModel(respond)

    runtime.model_factory = model_factory
    service = SlackService(cfg, engine=engine)
    await service.start()
    body = mention_event(user_id="U-OWNER", channel_id="C-TEAM", text="<@U-BOT-PRODUCT> assess this")
    body["event"].pop("channel_type", None)
    await service.dispatch_for_tests("product", body, channel_filter="channel")
    await _finish(engine)
    root = storage.list_recent_root_runs()[0]
    assert root.answer == "Product recommendation"
    assert '"requests": 5' in root.usage_json
    assert {run.agent_id for run in storage.list_child_runs(root.id)} == {"researcher", "developer"}
    assert {"read_repo_file", "git_diff_file"} <= model_tools["developer"]
    assert {"search_web", "read_web_page"} <= model_tools["researcher"]
    for role, expected in {
        "researcher": "Research finding", "developer": "Developer estimate",
        "product": "Product recommendation",
    }.items():
        posts = service.client_for(role).posts
        assert posts[-1]["text"] == expected
        assert all(post["thread_ts"] == body["event"]["ts"] for post in posts)
    dashboard = TestClient(
        create_app(cfg.database_path, dashboard_settings=cfg.dashboard_settings)
    )
    detail = dashboard.get(
        f"/api/tasks/{root.id}",
        headers={"Host": "127.0.0.1"},
    )
    assert detail.status_code == 200
    runs = detail.json()["runs"]
    assert {run["agent_id"] for run in runs} == {
        "product",
        "researcher",
        "developer",
    }


async def test_threaded_dm_context_and_permalink_failure(local_settings):
    cfg = local_settings
    storage, _, runtime, engine = build_execution_stack(cfg)
    engine.services.fixed_reply_only = False
    prompts = []

    def respond(messages, info):
        prompts.append(str(messages[-1]))
        assert "delegate_task" not in {tool.name for tool in info.function_tools}
        return ModelResponse(parts=[TextPart(f"reply-{len(prompts)}")])

    class Client(RecordingClient):
        async def chat_getPermalink(self, **kwargs):
            raise TimeoutError

    runtime.model_factory = lambda *_: FunctionModel(respond)
    service = SlackService(cfg, engine=engine, clients={"product": Client()})
    await service.start()
    for i, (message, thread) in enumerate(
        (("unthreaded", None), ("first threaded note", "1.0"), ("followup", "1.0")), start=2,
    ):
        body = dm_event(user_id="U-OWNER", channel_id="D-PRODUCT", text=message, ts=f"{i}.0")
        if thread:
            body["event"]["thread_ts"] = thread
        await service.dispatch_for_tests("product", body)
        await _finish(engine)
    assert "first threaded note" in prompts[-1]
    assert "reply-2" in prompts[-1]
    assert "unthreaded" not in prompts[-1]
    assert prompts[-1].count("followup") == 1
    assert all(run.delivery_state == DeliveryState.DELIVERED for run in storage.list_recent_root_runs())


async def test_configured_deadline_releases_active_slot(local_settings):
    cfg = local_settings
    cfg.limits.run_deadline_seconds = 0.02
    storage, _, runtime, engine = build_execution_stack(cfg)
    engine.services.fixed_reply_only = False

    async def stalled(messages, info):
        await asyncio.sleep(10)

    runtime.model_factory = lambda *_: FunctionModel(stalled)
    service = SlackService(cfg, engine=engine)
    await service.start()
    await service.dispatch_for_tests(
        "product", dm_event(user_id="U-OWNER", channel_id="D-PRODUCT", text="Slow task"),
    )
    await _finish(engine)
    assert storage.get_active_root_run() is None
    run = storage.list_recent_root_runs()[0]
    assert run.status == RunStatus.FAILED
    assert "TimeoutError" in run.failure_summary


async def test_redirect_destination_is_checked_before_request():
    calls = []

    class Redirect:
        async def __aenter__(self):
            return SimpleNamespace(status=302, headers={"Location": "http://localhost/"})

        async def __aexit__(self, *args):
            pass

    class Client:
        def get(self, url, *, allow_redirects):
            assert allow_redirects is False
            calls.append(url)
            return Redirect()

    def resolver(host):
        return [(None, None, None, None, ("93.184.216.34", 0))]

    with pytest.raises(WebReadError, match="Local destinations"):
        await read_public_page("https://example.com/", session=Client(), resolver=resolver)
    assert calls == ["https://example.com/"]


async def test_native_search_requests_are_bounded_and_return_citations(local_settings, monkeypatch):
    requests = []

    class Client:
        def __init__(self, *, api_key, max_retries, timeout):
            assert max_retries == 0
            self.responses = self

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

        async def create(self, **kwargs):
            requests.append(kwargs)
            citation = SimpleNamespace(type="url_citation", url="https://example.com/", title="Source")
            text = SimpleNamespace(type="output_text", annotations=[citation])
            return SimpleNamespace(
                output=[SimpleNamespace(type="message", content=[text])],
                output_text="Example finding",
                usage=SimpleNamespace(input_tokens=8, output_tokens=7),
            )

    monkeypatch.setattr("tools.web_search.AsyncOpenAI", Client)
    usage = RunUsage()
    local_settings.limits.max_model_responses = 1
    result = await search_openai("public query", local_settings, usage, "researcher")
    assert result.status == "completed"
    assert result.references[0].url == "https://example.com/"
    assert requests[0]["max_tool_calls"] == 1
    assert usage.requests == 1 and usage.total_tokens == 15
    result = await search_openai("another query", local_settings, usage, "researcher")
    assert result.status == "unavailable"
    assert len(requests) == 1
