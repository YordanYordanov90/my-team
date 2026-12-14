"""Application settings: env, agent YAML, and local Slack bindings."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml
from dotenv import dotenv_values
from pydantic import BaseModel, Field, SecretStr, ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parent

AGENTS_DIR = ROOT_DIR / "agents"
DEFAULT_CONFIG_PATH = ROOT_DIR / "config.local.yaml"
EXAMPLE_CONFIG_PATH = ROOT_DIR / "config.example.yaml"


class AgentDefinition(BaseModel):
    id: str
    name: str
    instructions: str
    model: str | None = None
    tools: list[str] = Field(default_factory=list)
    allowed_peers: list[str] = Field(default_factory=list)


class SlackBinding(BaseModel):
    agent_id: str
    slack_app_id: str
    bot_user_id: str
    enabled: bool = True
    bot_token_env: str
    app_token_env: str

class ChannelConfig(BaseModel):
    channel_id: str
    eligible_agent_ids: list[str] = Field(default_factory=list)


class RepositoryConfig(BaseModel):
    alias: str
    root: str
    allowed_files: list[str] = Field(default_factory=list)


class LocalConfig(BaseModel):
    channels: list[ChannelConfig] = Field(default_factory=list)
    slack_bindings: list[SlackBinding] = Field(default_factory=list)
    repositories: list[RepositoryConfig] = Field(default_factory=list)


class RuntimeLimits(BaseModel):
    run_deadline_seconds: float = 90.0
    max_model_responses: int = 10
    max_total_tokens: int = 24_000
    max_tool_calls: int = 12
    max_delegations: int = 3
    max_delegation_depth: int = 2
    history_message_limit: int = 20
    history_char_limit: int = 12_000


class EnvSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    slack_workspace_id: str = ""
    slack_owner_user_id: str = ""
    openai_api_key: str = ""
    openai_model: str = "gpt-4.1-mini"
    database_path: str = ".data/my-team.sqlite3"
    model_execution_enabled: bool = False  # set MODEL_EXECUTION_ENABLED=true for live model replies


class DashboardSettings(BaseModel):
    """Viewer configuration without Slack or model credentials."""

    workspace_id: str
    agents: dict[str, AgentDefinition]
    enabled_agent_ids: frozenset[str]

    def agent_display_name(self, agent_id: str) -> str:
        agent = self.agents.get(agent_id)
        if agent is None:
            return agent_id
        return agent.name


def validate_dashboard_settings(settings: DashboardSettings) -> list[str]:
    errors: list[str] = []
    if not settings.workspace_id:
        errors.append("Missing SLACK_WORKSPACE_ID")
    agent_ids = set(settings.agents)
    for agent_id in settings.enabled_agent_ids:
        if agent_id not in agent_ids:
            errors.append(f"Enabled binding references unknown agent id {agent_id!r}")
    return errors


class AppSettings(BaseModel):
    env: EnvSettings
    agents: dict[str, AgentDefinition]
    local: LocalConfig
    limits: RuntimeLimits = Field(default_factory=RuntimeLimits)
    agents_dir: Path = AGENTS_DIR
    database_path: Path
    credentials: dict[str, SecretStr] = Field(default_factory=dict, exclude=True, repr=False)

    def slack_tokens(self, binding: SlackBinding) -> tuple[str, str]:
        bot = self.credentials.get(binding.bot_token_env)
        app = self.credentials.get(binding.app_token_env)
        return (bot.get_secret_value() if bot else "", app.get_secret_value() if app else "")

    @property
    def enabled_bindings(self) -> list[SlackBinding]:
        return [b for b in self.local.slack_bindings if b.enabled]

    def binding_for_agent(self, agent_id: str) -> SlackBinding | None:
        for binding in self.local.slack_bindings:
            if binding.agent_id == agent_id:
                return binding
        return None

    def binding_by_bot_user_id(self, bot_user_id: str) -> SlackBinding | None:
        for binding in self.local.slack_bindings:
            if binding.bot_user_id == bot_user_id:
                return binding
        return None

    def agent_for_binding(self, binding: SlackBinding) -> AgentDefinition:
        agent = self.agents.get(binding.agent_id)
        if agent is None:
            raise ValueError(f"Unknown agent id {binding.agent_id!r} for Slack binding")
        return agent

    @property
    def dashboard_settings(self) -> DashboardSettings:
        return DashboardSettings(
            workspace_id=self.env.slack_workspace_id,
            agents=self.agents,
            enabled_agent_ids=frozenset(b.agent_id for b in self.enabled_bindings),
        )


class ConfigValidationError(Exception):
    """Raised when configuration fails validation."""

    def __init__(self, messages: list[str]) -> None:
        self.messages = messages
        super().__init__("; ".join(messages))


def _load_yaml_file(path: Path) -> Any:
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ConfigValidationError([f"Cannot read config file {path}: {exc}"]) from exc
    try:
        return yaml.safe_load(raw)
    except yaml.YAMLError as exc:
        raise ConfigValidationError([f"Malformed YAML in {path}: {exc}"]) from exc


def load_agent_definitions(agents_dir: Path) -> dict[str, AgentDefinition]:
    if not agents_dir.is_dir():
        raise ConfigValidationError([f"Agents directory not found: {agents_dir}"])
    agents: dict[str, AgentDefinition] = {}
    for path in sorted(agents_dir.glob("*.yaml")):
        data = _load_yaml_file(path)
        try:
            agent = AgentDefinition.model_validate(data)
        except ValidationError as exc:
            raise ConfigValidationError([f"Invalid agent definition in {path}: {exc}"]) from exc
        if agent.id in agents:
            raise ConfigValidationError([f"Duplicate agent id {agent.id!r} in {agents_dir}"])
        agents[agent.id] = agent
    return agents


def load_local_config(path: Path) -> LocalConfig:
    if not path.is_file():
        raise ConfigValidationError(
            [f"Local config not found: {path}. Copy config.example.yaml to config.local.yaml."]
        )
    data = _load_yaml_file(path)
    if data is None:
        data = {}
    try:
        return LocalConfig.model_validate(data)
    except ValidationError as exc:
        raise ConfigValidationError([f"Invalid local config in {path}: {exc}"]) from exc


def validate_app_settings(settings: AppSettings) -> list[str]:
    errors: list[str] = []
    agents = settings.agents

    if not settings.env.slack_workspace_id:
        errors.append("Missing SLACK_WORKSPACE_ID")
    if not settings.env.slack_owner_user_id:
        errors.append("Missing SLACK_OWNER_USER_ID")

    agent_ids = set(agents)
    app_ids: set[str] = set()
    bot_ids: set[str] = set()
    bound_agent_ids: set[str] = set()

    for binding in settings.local.slack_bindings:
        if binding.agent_id in bound_agent_ids:
            errors.append(f"Duplicate Slack binding for agent id {binding.agent_id!r}")
        bound_agent_ids.add(binding.agent_id)
        if binding.agent_id not in agent_ids:
            errors.append(f"Slack binding references unknown agent id {binding.agent_id!r}")
        if binding.slack_app_id in app_ids:
            errors.append(f"Duplicate slack_app_id {binding.slack_app_id!r}")
        app_ids.add(binding.slack_app_id)
        if binding.bot_user_id in bot_ids:
            errors.append(f"Duplicate bot_user_id {binding.bot_user_id!r}")
        bot_ids.add(binding.bot_user_id)
        agent_def = agents.get(binding.agent_id)
        if agent_def:
            for peer in agent_def.allowed_peers:
                if peer not in agent_ids:
                    errors.append(
                        f"Agent {binding.agent_id!r} allows unknown peer {peer!r}"
                    )

    for channel in settings.local.channels:
        for agent_id in channel.eligible_agent_ids:
            if agent_id not in agent_ids:
                errors.append(
                    f"Channel {channel.channel_id!r} lists unknown agent id {agent_id!r}"
                )

    enabled = settings.enabled_bindings
    if not enabled:
        errors.append("At least one Slack binding must be enabled")

    for binding in enabled:
        bot, app = settings.slack_tokens(binding)
        if not bot:
            errors.append(f"Missing enabled bot token env {binding.bot_token_env}")
        if not app:
            errors.append(f"Missing enabled app token env {binding.app_token_env}")

    if settings.env.model_execution_enabled:
        if not settings.env.openai_api_key:
            errors.append("Missing OPENAI_API_KEY (model execution is enabled)")
        if not settings.env.openai_model.strip():
            errors.append("Missing OPENAI_MODEL (model execution is enabled)")

    for agent in agents.values():
        for tool_id in agent.tools:
            if not tool_id:
                errors.append(f"Agent {agent.id!r} has empty tool id")

    return errors


def load_dashboard_settings(
    *,
    env: dict[str, str] | None = None,
    config_path: Path | None = None,
    agents_dir: Path | None = None,
) -> DashboardSettings:
    values = {**dotenv_values(".env"), **os.environ} if env is None else env
    normalized = {key.lower(): value for key, value in values.items() if value is not None}
    env_settings = EnvSettings(
        _env_file=None,
        **{
            name: normalized.get(name, field.default)
            for name, field in EnvSettings.model_fields.items()
        },
    )
    agents = load_agent_definitions(agents_dir or AGENTS_DIR)
    local = load_local_config(config_path or DEFAULT_CONFIG_PATH)
    enabled = frozenset(
        binding.agent_id for binding in local.slack_bindings if binding.enabled
    )
    settings = DashboardSettings(
        workspace_id=env_settings.slack_workspace_id,
        agents=agents,
        enabled_agent_ids=enabled,
    )
    errors = validate_dashboard_settings(settings)
    if errors:
        raise ConfigValidationError(errors)
    return settings


def load_settings(
    *,
    env: dict[str, str] | None = None,
    config_path: Path | None = None,
    agents_dir: Path | None = None,
    model_execution_enabled: bool | None = None,
) -> AppSettings:
    values = {**dotenv_values(".env"), **os.environ} if env is None else env
    normalized = {key.lower(): value for key, value in values.items() if value is not None}
    env_settings = EnvSettings(
        _env_file=None,
        **{
            name: normalized.get(name, field.default)
            for name, field in EnvSettings.model_fields.items()
        },
    )
    if model_execution_enabled is not None:
        env_settings = env_settings.model_copy(
            update={"model_execution_enabled": model_execution_enabled}
        )
    agents = load_agent_definitions(agents_dir or AGENTS_DIR)
    local = load_local_config(config_path or DEFAULT_CONFIG_PATH)
    database_path = Path(env_settings.database_path)
    if not database_path.is_absolute():
        database_path = ROOT_DIR / database_path
    settings = AppSettings(
        env=env_settings,
        agents=agents,
        local=local,
        database_path=database_path,
        credentials={
            name: SecretStr(values[name])
            for binding in local.slack_bindings
            for name in (binding.bot_token_env, binding.app_token_env)
            if values.get(name)
        },
    )
    errors = validate_app_settings(settings)
    if errors:
        raise ConfigValidationError(errors)
    return settings


def format_check_result(settings: AppSettings) -> str:
    enabled = [b.agent_id for b in settings.enabled_bindings]
    lines = [
        "Configuration OK",
        "  workspace: configured",
        "  owner: configured",
        f"  agents: {', '.join(sorted(settings.agents))}",
        f"  enabled Slack apps: {', '.join(enabled)}",
        f"  database: {settings.database_path.name}",
        f"  model execution: {'on' if settings.env.model_execution_enabled else 'off'}",
    ]
    return "\n".join(lines)
