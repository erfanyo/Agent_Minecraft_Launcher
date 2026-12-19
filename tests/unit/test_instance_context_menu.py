"""Shared native instance-menu data and command routing."""
from types import SimpleNamespace
from unittest.mock import Mock, patch

from PySide6.QtCore import QPoint

from launcher_app.ai.ai_focus_mode import AIFocusSidebar
from launcher_app.instances.instance_metadata import HORIZON_EDITION
from launcher_app.ui.workspace.library import LibraryActions


def _owner(online=None):
    owner = Mock()
    owner._command_setup.return_value._online_mod_menu_entries.return_value = online or []
    owner.game_dir_for.side_effect = lambda instance_id: f"/games/{instance_id}"
    return owner


def test_regular_instance_has_native_config_submenu_and_common_actions():
    inst = {"id": "alpha", "base": "1.21.1", "loader": "fabric"}
    online = [{"key": "essential", "label": "一键配置 Essential…", "hint": "supported"}]
    owner = _owner(online)
    entries = LibraryActions._instance_menu_entries(owner, inst)
    assert [entry["key"] for entry in entries[0]["children"]] == [
        "bridge", "rcon", "essential"]
    assert entries[0]["children"][1]["hint"]
    assert [entry.get("key") for entry in entries[1:]] == [
        "rename", "backup", "folder", None, "delete"]


def test_horizon_replaces_config_submenu_without_losing_common_actions():
    owner = _owner()
    inst = {"id": "horizon", "edition": HORIZON_EDITION}
    entries = LibraryActions._instance_menu_entries(owner, inst)
    assert entries[0]["key"] == "horizon"
    assert all("children" not in entry for entry in entries)
    owner._command_setup.assert_not_called()


def test_command_dispatch_preserves_instance_identity_and_rejects_unknown_commands():
    inst = {"id": "alpha"}
    owner = _owner()
    calls = {
        "horizon": "_change_horizon_version",
        "bridge": "_one_click_bridge_for",
        "rcon": "_one_click_rcon_for",
        "rename": "_rename_instance",
        "backup": "backup_current_instance",
        "delete": "_delete_instance",
    }
    for command, method in calls.items():
        target = getattr(owner, method)
        target.reset_mock()
        assert LibraryActions._on_instance_menu_command(owner, inst, command)
        target.assert_called_once_with(inst)
    for slug in ("essential", "e4mc"):
        owner._one_click_online_mod_for.reset_mock()
        assert LibraryActions._on_instance_menu_command(owner, inst, slug)
        owner._one_click_online_mod_for.assert_called_once_with(inst, slug)
    with patch("launcher_app.ui.workspace.library.open_path") as open_path:
        assert LibraryActions._on_instance_menu_command(owner, inst, "folder")
        open_path.assert_called_once_with("/games/alpha")
    assert not LibraryActions._on_instance_menu_command(owner, inst, "unknown")
    assert not LibraryActions._on_instance_menu_command(owner, {}, "delete")


def test_online_mod_entries_include_only_supported_commands_and_hints():
    from launcher_app.ui.command_setup_controller import CommandSetupController
    controller = CommandSetupController(
        parent=Mock(), game_dir_for=Mock(), submit=Mock(),
        show_status=Mock(), clear_status=Mock())
    inst = {"id": "alpha", "base": "1.21.1", "loader": "fabric"}
    with patch("launcher_app.runtime.online_mods.mod_supported",
               side_effect=lambda slug, *_: slug == "essential"):
        entries = controller._online_mod_menu_entries(inst)
    assert [entry["key"] for entry in entries] == ["essential"]
    assert "1.21.1" in entries[0]["hint"] and "fabric" in entries[0]["hint"]
    assert controller._online_mod_menu_entries(
        {"id": "vanilla", "base": "1.21.1", "loader": "vanilla"}) == []


def test_home_menu_request_opens_quick_view_with_shared_entries():
    owner = _owner()
    inst = {"id": "alpha"}
    entries = [{"key": "rename", "label": "重命名实例…"}]
    owner._instance_menu_entries.return_value = entries
    position = QPoint(40, 60)
    LibraryActions._show_instance_menu(owner, inst, position)
    owner.home_panel.library_view.open_menu.assert_called_once_with(inst, entries, position)


def test_ai_sidebar_uses_its_own_quick_menu_and_shared_dispatcher():
    inst = {"id": "alpha"}
    entries = [{"key": "rename", "label": "重命名实例…"}]
    launcher = Mock()
    launcher.home_panel.current_instance.return_value = inst
    launcher._instance_menu_entries.return_value = entries
    sidebar = SimpleNamespace(
        _rows=[{"kind": "instance", "key": "alpha"}],
        _select_instance=Mock(), launcher=launcher, sessions=Mock())
    AIFocusSidebar._instance_context_menu(sidebar, 0, 18, 24)
    sidebar._select_instance.assert_called_once_with("alpha")
    sidebar.sessions.openInstanceMenu.assert_called_once_with(entries, 18, 24)
    AIFocusSidebar._on_instance_command(sidebar, "rename")
    launcher._on_instance_menu_command.assert_called_once_with(inst, "rename")
