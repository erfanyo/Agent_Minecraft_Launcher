import pytest
from PySide6.QtCore import QObject, Signal
from PySide6.QtTest import QTest
from launcher_app.ui.workspace.scene_tabs import SETTINGS, ShellPageHost
from launcher_app.ui.workspace.workspace_shell import WorkspaceShell

pytestmark = pytest.mark.ui


def track_window(qtbot, window):
    from pytestqt.qtbot import _add_widget
    _add_widget(qtbot._request.node, window)
    return window


class _FakeOnline(QObject):
    connectionChanged = Signal()
    connected = False


class _FakeWindow(QObject):
    def __init__(self):
        super().__init__()
        self.online_center = _FakeOnline()
        self.detail_pages = ()
        self._settings_open = False
        self._ai_focus_mode = False
        self._my_inst_tab_idx = 0
        self.settings_opened = False

    def open_settings(self):
        self.settings_opened = True

    def _close_settings(self):
        self._settings_open = False

    def _toggle_ai_focus_mode(self):
        self._ai_focus_mode = not self._ai_focus_mode

    def _sync_details_tab(self):
        pass


def test_scene_tabs_hosts_quick_pages(qtbot, qapp):
    shell = WorkspaceShell()
    tabs = ShellPageHost(shell)
    track_window(qtbot, shell)
    shell.resize(800, 600)
    shell.show()
    QTest.qWait(150)

    shell.create_page("DetailsEmpty.qml", {}, name="home")
    shell.create_page("DetailsEmpty.qml", {}, name="settings")
    home = object()
    settings = object()
    tabs.add_scene_page(home, "home", "首页")
    tabs.add_scene_page(settings, "settings", "设置")

    assert tabs.count() == 2
    assert tabs.currentIndex() == 0
    assert tabs.currentWidget() is home
    assert shell.current_page_name() == "home"
    assert tabs.tabText(0) == "首页"
    assert tabs.is_workspace_page(home)
    assert tabs.is_workspace_page(settings)

    tabs.setCurrentWidget(settings)
    assert tabs.currentIndex() == 1
    assert tabs.currentWidget() is settings
    assert shell.current_page_name() == "settings"
    tabs.setCurrentIndex(0)
    assert tabs.currentWidget() is home
    assert shell.current_page_name() == "home"


def test_scene_tabs_navigation_entries_and_routes(qtbot, qapp):
    shell = WorkspaceShell()
    tabs = ShellPageHost(shell)
    track_window(qtbot, shell)
    shell.show()
    QTest.qWait(100)
    shell.attach_title("AMCL", shell)
    window = _FakeWindow()
    shell.create_page("DetailsEmpty.qml", {}, name="home")
    shell.create_page("DetailsEmpty.qml", {}, name="online")
    home = object()
    online = scene = object()
    window.online_center = _FakeOnline()
    window.detail_pages = (object(),)
    tabs.add_scene_page(home, "home", "首页")
    tabs.add_scene_page(online, "online", "联机")
    tabs.attach_navigation(shell.title_bar, window)

    entries = shell.title_item.property("entries")
    assert [entry["label"] for entry in entries] == ["首页", "联机", "设置"]
    assert entries[-1]["route"] == SETTINGS
    tabs.navigate(1)
    assert tabs.currentIndex() == 1
    assert shell.current_page_name() == "online"
    tabs.navigate(SETTINGS)
    assert window.settings_opened
