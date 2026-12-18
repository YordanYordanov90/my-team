from __future__ import annotations

import importlib

from tests.test_dashboard_overview import _dashboard_client


def test_dashboard_spa_route(tmp_path, one_app_env, one_app_config):
    client, _, _ = _dashboard_client(tmp_path, one_app_env, one_app_config)
    assert 'id="root"' in client.get("/usage", headers={"Host": "127.0.0.1"}).text


def test_main_module_does_not_import_dashboard():
    import main

    importlib.reload(main)
    assert "integrations.dashboard" not in main.__dict__