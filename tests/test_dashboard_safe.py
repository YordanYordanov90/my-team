from __future__ import annotations

from core.dashboard_safe import safe_slack_permalink


def test_safe_slack_permalink_accepts_https_slack():
    url = "https://workspace.slack.com/archives/C123/p1234567890"
    assert safe_slack_permalink(url) == url


def test_safe_slack_permalink_rejects_non_https():
    assert safe_slack_permalink("http://slack.com/x") is None


def test_safe_slack_permalink_rejects_untrusted_hosts():
    assert safe_slack_permalink("https://evil.example/thread") is None