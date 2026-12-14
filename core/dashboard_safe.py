"""Privacy helpers for dashboard read models."""

from __future__ import annotations

import json
from urllib.parse import urlparse

from storage import RunRecord


def short_run_id(run_id: str) -> str:
    compact = run_id.replace("-", "")
    return f"#{compact[:6].lower()}"


def run_source_kind(run: RunRecord) -> str:
    return "dm" if run.channel_id is None else "channel"


def run_label(*, agent_display_name: str, run: RunRecord) -> str:
    source = "DM" if run.channel_id is None else "Channel"
    return f"{agent_display_name} · {source} · {short_run_id(run.id)}"


def safe_slack_permalink(url: str | None) -> str | None:
    if not url:
        return None
    try:
        parsed = urlparse(url)
    except ValueError:
        return None
    if parsed.scheme != "https":
        return None
    host = (parsed.hostname or "").lower()
    if host != "slack.com" and not host.endswith(".slack.com"):
        return None
    return url


def safe_usage_summary(usage_json: str | None) -> dict[str, int] | None:
    if not usage_json:
        return None
    try:
        raw = json.loads(usage_json)
    except json.JSONDecodeError:
        return None
    if not isinstance(raw, dict):
        return None
    summary: dict[str, int] = {}
    for key in ("requests", "total_tokens"):
        value = raw.get(key)
        if isinstance(value, int) and value >= 0:
            summary[key] = value
        elif isinstance(value, float) and value.is_integer() and value >= 0:
            summary[key] = int(value)
    return summary or None


def safe_failure_summary(value: str | None) -> str | None:
    if value is None:
        return None
    trimmed = value.strip()
    return trimmed or None