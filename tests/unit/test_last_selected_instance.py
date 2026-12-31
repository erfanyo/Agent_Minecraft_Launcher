import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from PySide6.QtCore import Qt

from launcher_app.ui.version_home import VersionHomeController
from launcher_app.ui.workspace.instance_catalog import InstanceCatalog
from launcher_app.ui.workspace.library import LibraryActions


class _FakeCatalog:
    def __init__(self, rows):
        self._rows = list(rows)

    def refresh(self):
        return list(self._rows)

    def write_record(self, _rows):
        return None


class _HomeStub:
    def __init__(self, on_selected):
        self._server_mode = False
        self.settings = {}
        self._on_selected_cb = on_selected

    def _on_selection_changed(self, current, _previous):
        inst = current.data(Qt.ItemDataRole.UserRole) if current is not None else None
        self._on_selected_cb(inst)


    def set_current_instances(self, _rows):
        return None


class _Host(LibraryActions):
    def __init__(self, source_rows, game_dir):
        from settings import load_settings
        self.settings = load_settings()
        self.instance_list = InstanceCatalog()
        self.instance_catalog = _FakeCatalog(source_rows)
        self.main_tabs = SimpleNamespace(currentWidget=lambda: None)
        self.detail_pages = ()
        self.ai_dock = SimpleNamespace(update_focus_target=lambda *_: None)
        self.home_panel = _HomeStub(self._on_instance_selected)
        self.home_panel.settings = self.settings
        self.resource_center = SimpleNamespace(refresh_browser_instances=lambda _rows: None)
        self._instance_icon = lambda _iid: None
        self._watch_versions_dir = lambda: None
        self._ai_focus_mode = False
        self._game_dir = str(game_dir)
        self.instance_list.currentItemChanged.connect(self.home_panel._on_selection_changed)


def _rows(*ids):
    return [{"id": i, "name": i, "base": "1.21.1", "label": i} for i in ids]


def _make_game_dir(base):
    versions = Path(base) / "versions"
    versions.mkdir(parents=True, exist_ok=True)
    return base


def test_selection_without_launch_is_persisted_and_restored_next_run():
    with tempfile.TemporaryDirectory() as tmp:
        cfg = Path(tmp) / "config.json"
        game_dir = _make_game_dir(tmp)
        with patch("settings.CONFIG_PATH", str(cfg)), patch("paths.GAME_DIR", str(game_dir)):
            # Run 1: user selects "bravo" in the list but never launches it.
            host1 = _Host(_rows("alpha", "bravo", "charlie"), game_dir)
            host1.refresh_instances()
            assert host1.instance_list.currentRow() == 0  # nothing saved yet -> first row
            idx = next(i for i in range(host1.instance_list.count())
                       if host1.instance_list.item(i).data(Qt.ItemDataRole.UserRole)["id"] == "bravo")
            host1.instance_list.setCurrentRow(idx)
            assert cfg.exists(), "selecting an instance should write config.json"

            # Also change last_played to a different instance to prove selected wins.
            from settings import update_setting
            update_setting("last_played_instance", "alpha")

            # Run 2: a fresh launcher session restores "bravo", not "alpha".
            host2 = _Host(_rows("alpha", "bravo", "charlie"), game_dir)
            host2.refresh_instances()
            item = host2.instance_list.currentItem()
            assert item is not None
            assert item.data(Qt.ItemDataRole.UserRole)["id"] == "bravo"


def test_missing_remembered_instance_falls_back_to_first_row():
    with tempfile.TemporaryDirectory() as tmp:
        cfg = Path(tmp) / "config.json"
        game_dir = _make_game_dir(tmp)
        with patch("settings.CONFIG_PATH", str(cfg)), patch("paths.GAME_DIR", str(game_dir)):
            from settings import update_setting
            update_setting("last_selected_instance", "deleted-instance")

            host = _Host(_rows("alpha", "bravo"), game_dir)
            host.refresh_instances()
            assert host.instance_list.currentItem() is not None
            assert host.instance_list.currentItem().data(Qt.ItemDataRole.UserRole)["id"] == "alpha"

            # Clearing selection (e.g. empty load signal) must not wipe the saved record.
            host.home_panel._on_selection_changed(None, None)
            from settings import load_settings
            assert load_settings().get("last_selected_instance") == "alpha"
