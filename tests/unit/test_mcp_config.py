"""MCP configuration compatibility and Quick-row validation."""
import pytest

from launcher_app.browser.mcp_config import (
    format_mcp_entries,
    mcp_client_rows,
    parse_mcp_client_rows,
    parse_mcp_entries,
)


def test_legacy_entries_share_the_same_parser_and_formatter():
    clients = parse_mcp_entries(
        "http://127.0.0.1:8766/mcp;wiki>=uvx mc-wiki-mcp")
    assert clients == [
        {"name": "mcp1", "transport": "http", "url": "http://127.0.0.1:8766/mcp"},
        {"name": "wiki", "transport": "stdio", "command": ["uvx", "mc-wiki-mcp"]},
    ]
    assert parse_mcp_entries(format_mcp_entries(clients)) == clients


def test_quick_rows_roundtrip_without_connecting():
    saved = [
        {"name": "local", "transport": "http", "url": "http://127.0.0.1:8766/mcp"},
        {"name": "wiki", "transport": "stdio", "command": ["uvx", "mc-wiki-mcp"]},
    ]
    rows = mcp_client_rows(saved)
    assert rows == [
        {"name": "local", "transport": "http", "target": "http://127.0.0.1:8766/mcp"},
        {"name": "wiki", "transport": "stdio", "target": "uvx mc-wiki-mcp"},
    ]
    assert parse_mcp_client_rows(rows) == saved


def test_quick_rows_default_names_and_reject_invalid_targets():
    rows = [{"name": "", "transport": "http", "target": "https://example.com/mcp"}]
    assert parse_mcp_client_rows(rows)[0]["name"] == "mcp1"
    with pytest.raises(ValueError, match="HTTP 地址无效"):
        parse_mcp_client_rows([{"name": "bad", "transport": "http", "target": "file:///tmp/mcp"}])
    with pytest.raises(ValueError, match="缺少 stdio 命令"):
        parse_mcp_client_rows([{"name": "bad", "transport": "stdio", "target": "  "}])


def test_manager_dialog_synchronizes_legacy_plugin_page():
    from types import SimpleNamespace
    from unittest.mock import Mock, patch
    from launcher_app.ui.workspace.panels import WorkspacePanels

    clients = [{"name": "local", "transport": "http", "url": "http://127.0.0.1:8766/mcp"}]
    owner = SimpleNamespace(
        skill_mgr=SimpleNamespace(is_enabled=lambda _key: True),
        settings={"mcp_clients": clients},
        home_panel=Mock(),
        settings_center=SimpleNamespace(settings={}, _mcp_settings=Mock()),
    )
    dialog = Mock()
    with patch("launcher_app.ui.workspace.panels.SkillManagerDialog", return_value=dialog):
        WorkspacePanels.open_skill_manager(owner)
    dialog.exec.assert_called_once_with()
    assert owner.settings_center.settings["mcp_clients"] == clients
    owner.settings_center._mcp_settings.setProperty.assert_called_once_with(
        "clients", "http://127.0.0.1:8766/mcp")
