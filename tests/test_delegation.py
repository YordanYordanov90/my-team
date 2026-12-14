from __future__ import annotations

import time

from core.delegation import DelegationState, can_delegate
from settings import load_settings


def test_self_delegation_blocked(three_app_env, three_app_config, agents_dir):
    config_path, _ = three_app_config
    settings = load_settings(env=three_app_env, config_path=config_path, agents_dir=agents_dir)
    state = DelegationState(
        root_deadline=time.monotonic() + 60,
        max_delegations=3,
        max_depth=2,
    )
    reason = can_delegate(
        settings, state, "product", "product", channel_task=True
    )
    assert reason is not None


def test_dm_delegation_unavailable(one_app_env, one_app_config, agents_dir):
    config_path, _ = one_app_config
    settings = load_settings(env=one_app_env, config_path=config_path, agents_dir=agents_dir)
    state = DelegationState(
        root_deadline=time.monotonic() + 60,
        max_delegations=3,
        max_depth=2,
    )
    reason = can_delegate(
        settings, state, "product", "researcher", channel_task=False
    )
    assert "direct messages" in (reason or "").lower()