import pytest
from unittest.mock import patch
from PySide6.QtCore import QObject, QPoint, Qt
from PySide6.QtCore import Signal
from PySide6.QtGui import QPixmap
from PySide6.QtTest import QTest

from launcher_app.ai.chat_view import (ChatEntry, ChatMessageModel, ChatScene,
                                       _transcript_properties)
from launcher_app.ai.assistant_ui import _ChatInput
from launcher_app.ai.assistant import AIChatScene
from launcher_app.ai.ai_focus_mode import AIFocusSidebarScene, _sidebar_properties
from launcher_app.extensions.skill_manager import SkillManager
from launcher_app.core.i18n import t
from launcher_app.servers.server_center import server_workspace_labels
from launcher_app.servers.server_details import ServerDetailsScene
from launcher_app.ui.frameless_titlebar import TitleBarScene
from launcher_app.ui.instance_manager import InstanceManagerScene
from launcher_app.ui.resource_center import ResourceCenterScene
from launcher_app.ui.online_center import OnlineCenterScene
from settings.center import SettingsCenter, SettingsCenterScene
from launcher_app.ui.version_home import AccountSurfaceController
from launcher_app.ui.version_home_qml import VersionHomeScene
from PySide6.QtQuickWidgets import QQuickWidget
from launcher_app.ui.workspace.workspace_shell import WorkspaceShell

pytestmark = pytest.mark.ui


def track_window(qtbot, window):
    """Register a QWindow with pytest-qt's close/deleteLater teardown."""
    from pytestqt.qtbot import _add_widget
    _add_widget(qtbot._request.node, window)
    return window


def test_workspace_shell_hosts_version_home_as_scene_item(qtbot, qapp):
    shell = WorkspaceShell()
    track_window(qtbot, shell)
    shell.resize(1080, 720)
    shell.show()
    QTest.qWait(200)
    root = shell.rootObject()
    assert root.property("objectName") == "workspaceShell"

    page = shell.create_page("VersionHome.qml", {
        "accountLabels": AccountSurfaceController.account_labels(),
        "storageLabels": {"caption": t("存储路径:"), "remove": t('移除路径…')},
        "serverLabels": server_workspace_labels(),
        "emptyText": t("VERSION_HOME_NO_INSTANCE_SELECTED"),
    }, name="versionHome")
    assert page is not None
    scene = VersionHomeScene(shell, page, shell)
    shell.show_page(page)
    QTest.qWait(250)

    assert page.property("visible")
    assert page.window() is root.window()
    assert scene.tabs.currentIndex() == 0
    assert scene.import_btn.text() == t("VERSION_HOME_IMPORT_MODPACK")
    assert shell.findChildren(QQuickWidget) == []
    assert shell.page("versionHome") is page


def test_workspace_shell_hosts_settings_center_as_scene_item(qtbot, qapp):
    shell = WorkspaceShell()
    track_window(qtbot, shell)
    shell.resize(1080, 720)
    shell.show()
    QTest.qWait(200)
    root = shell.rootObject()

    page = shell.create_page("SettingsCenter.qml", {
        "entries": [], "active": -1,
        "hint": t("设置自动保存；插件启停需重启后生效"),
    }, name="settings")
    assert page is not None
    with patch.object(SettingsCenter, "_refresh_java_list"), \
         patch("launcher_app.extensions.plugin_manager.discover_plugins_meta", return_value={}):
        scene = SettingsCenterScene(shell, page, shell, settings={})
    shell.show_page(page)
    QTest.qWait(250)

    assert page.property("visible")
    assert page.window() is root.window()
    assert scene.shell.current_index() == 0
    assert scene.game_page.rootObject().window() is root.window()
    assert scene.surface is shell
    assert shell.findChildren(QQuickWidget) == []


def test_workspace_shell_hosts_online_center_as_scene_item(qtbot, qapp):
    shell = WorkspaceShell()
    track_window(qtbot, shell)
    shell.resize(1080, 720)
    shell.show()
    QTest.qWait(200)
    root = shell.rootObject()

    page = shell.create_page("OnlineCenter.qml", {"entries": [], "active": -1}, name="online")
    assert page is not None
    scene = OnlineCenterScene(shell, page, shell)
    shell.show_page(page)
    QTest.qWait(250)

    assert page.property("visible")
    assert page.window() is root.window()
    assert scene.shell.current_index() >= 0
    assert scene.surface is shell
    assert shell.findChildren(QQuickWidget) == []


def test_workspace_shell_hosts_server_details_as_scene_item(qtbot, qapp):
    shell = WorkspaceShell()
    track_window(qtbot, shell)
    shell.resize(1080, 720)
    shell.show()
    QTest.qWait(200)
    root = shell.rootObject()

    page = shell.create_page("ServerDetails.qml", {"entries": [], "active": -1}, name="serverDetails")
    assert page is not None
    scene = ServerDetailsScene(shell, page, shell)
    shell.show_page(page)
    QTest.qWait(250)

    assert page.property("visible")
    assert page.window() is root.window()
    assert scene.surface is shell
    assert scene._placeholder.rootObject().window() is root.window()
    assert shell.findChildren(QQuickWidget) == []


def test_workspace_shell_hosts_instance_details_as_scene_item(qtbot, qapp):
    shell = WorkspaceShell()
    track_window(qtbot, shell)
    shell.resize(1080, 720)
    shell.show()
    QTest.qWait(200)
    root = shell.rootObject()

    page = shell.create_page("InstanceDetails.qml", {"entries": [], "active": -1}, name="instanceDetails")
    assert page is not None
    scene = InstanceManagerScene(shell, page, shell)
    shell.show_page(page)
    QTest.qWait(250)

    assert page.property("visible")
    assert page.window() is root.window()
    assert scene.surface is shell
    assert scene._placeholder.rootObject().window() is root.window()
    assert shell.findChildren(QQuickWidget) == []


def test_workspace_shell_hosts_resource_center_as_scene_item(qtbot, qapp):
    shell = WorkspaceShell()
    track_window(qtbot, shell)
    shell.resize(1080, 720)
    shell.show()
    QTest.qWait(200)
    root = shell.rootObject()

    page = shell.create_page("ResourceCenter.qml", {"entries": [], "active": -1}, name="resources")
    assert page is not None
    scene = ResourceCenterScene(shell, page, shell, auto_load_versions=False)
    shell.show_page(page)
    QTest.qWait(250)

    assert page.property("visible")
    assert page.window() is root.window()
    assert scene.surface is shell
    assert scene.menu.count() > 0
    assert scene.download_tab is not None
    assert scene._root is page


def test_workspace_shell_hosts_ai_transcript_as_scene_item(qtbot, qapp):
    shell = WorkspaceShell()
    track_window(qtbot, shell)
    shell.resize(1080, 720)
    shell.show()
    QTest.qWait(200)
    root = shell.rootObject()

    messages = ChatMessageModel()
    page = shell.create_page("AiTranscript.qml", _transcript_properties(messages, False), name="ai")
    assert page is not None
    scene = ChatScene(shell, page, messages)
    shell.show_page(page)
    QTest.qWait(250)
    scene.set_entries([ChatEntry(kind="user", text="hello")])
    QTest.qWait(150)

    assert page.property("visible")
    assert page.window() is root.window()
    assert scene.form is not None and scene.tools is not None
    assert scene.messages.rowCount() == 1


def test_workspace_shell_hosts_ai_composer_as_scene_item(qtbot, qapp):
    shell = WorkspaceShell()
    track_window(qtbot, shell)
    shell.resize(1080, 720)
    shell.show()
    QTest.qWait(200)

    messages = ChatMessageModel()
    page = shell.create_page("AiTranscript.qml", _transcript_properties(messages, False), name="ai")
    scene = ChatScene(shell, page, messages)
    input_box = _ChatInput(scene, page)
    shell.show_page(page)
    QTest.qWait(200)
    input_box.setText("草稿")
    QTest.qWait(100)

    assert input_box.text() == "草稿"
    assert input_box.area.property("visible")
    assert input_box.form is not None


def test_workspace_shell_hosts_ai_controller_as_scene_item(qtbot, qapp):
    class Host(QObject):
        def __init__(self):
            super().__init__()
            self.settings = {}
            self.skill_mgr = SkillManager(self, {})

    host = Host()
    shell = WorkspaceShell()
    track_window(qtbot, shell)
    shell.resize(1080, 720)
    shell.show()
    QTest.qWait(200)
    messages = ChatMessageModel()
    page = shell.create_page("AiTranscript.qml", _transcript_properties(messages, False), name="ai")
    scene = AIChatScene(host, page, messages, host.settings)
    shell.show_page(page)
    QTest.qWait(200)
    scene._append_ai("hello")
    QTest.qWait(100)

    assert scene.history.messages.rowCount() >= 2
    assert scene.input.form is not None
    assert scene.tabs is page
    assert scene._dock_header is not None
    assert scene._dock_header.mode_button is not None
    assert scene._resize_frame is None
    assert scene.tasks is not None
    assert scene.create_log_page() is not None


def test_workspace_shell_hosts_title_bar_as_scene_item(qtbot, qapp):
    shell = WorkspaceShell()
    track_window(qtbot, shell)
    shell.resize(1080, 720)
    shell.show()
    QTest.qWait(200)

    page = shell.attach_title("AMCL", shell)
    assert page is not None
    assert isinstance(shell.title_bar, TitleBarScene)
    QTest.qWait(200)
    shell.title_bar.add_status_action("测试状态")
    empty = shell.create_page("DetailsEmpty.qml", {}, name="empty")
    assert empty.property("height") == shell.height() - 40

    assert page.property("height") == 40
    assert page.property("statusActions")[0]["text"] == "测试状态"
    assert page.window() is shell.rootObject().window()


def test_workspace_shell_navigation_routes_and_page_names(qtbot, qapp):
    shell = WorkspaceShell()
    track_window(qtbot, shell)
    shell.show()
    QTest.qWait(150)
    shell.attach_title("AMCL", shell)
    empty = shell.create_page("DetailsEmpty.qml", {}, name="empty")

    routes = []
    shown_names = []
    shell.route_chosen.connect(routes.append)
    shell.page_changed.connect(shown_names.append)
    shell.set_navigation([
        {"route": 0, "label": "我的实例"},
        {"route": 1, "label": "设置"},
    ], 0)
    assert shell.title_item.property("entries")[1]["label"] == "设置"
    assert shell.title_item.property("active") == 0
    shell.title_item.chosen.emit(1)
    shell.show_page_by_name("empty")
    QTest.qWait(100)

    assert routes == [1]
    assert shell.current_page_name() == "empty"
    assert shown_names[-1] == "empty"
    shell.set_active_route(1)
    assert shell.title_item.property("active") == 1
    assert empty.property("visible")


def test_workspace_shell_preview_wallpaper_contract(qtbot, qapp):
    shell = WorkspaceShell()
    track_window(qtbot, shell)
    shell.resize(400, 300)
    shell.show()
    QTest.qWait(150)

    pixmap = QPixmap(16, 16)
    pixmap.fill(Qt.GlobalColor.black)
    shell.set_wallpaper(pixmap, 0.5)
    assert shell.enabled
    assert shell.mask_strength == 0.5
    layer = shell._wallpaper_layer
    w, h = shell.size().width(), shell.size().height()
    assert layer.sample.size().toSize() == shell.size()
    assert layer.sample.topLeft().toPoint() == QPoint((max(w, h) - w) // 2,
                                                       (max(w, h) - h) // 2)
    shell.set_mask_strength(0.7)
    assert shell.mask_strength == 0.7
    assert layer.sample.topLeft().toPoint() == QPoint((max(w, h) - w) // 2,
                                                       (max(w, h) - h) // 2)
    shared = QPixmap(432, 300)
    shared.fill(Qt.GlobalColor.darkGray)
    shell.set_shared_view(shared, 16, 0, 0.5)
    assert layer.sample.topLeft().toPoint() == QPoint(16, 0)
    assert shell._preview_offset == QPoint(16, 0)
    shell.clear()
    assert not shell.enabled


def test_workspace_shell_hosts_ai_sidebar_as_scene_item(qtbot, qapp):
    class InstanceList(QObject):
        currentItemChanged = Signal(object, object)

        def count(self):
            return 0

        def item(self, index):
            return None

        def currentItem(self):
            return None

        def setCurrentRow(self, row):
            pass

        def setCurrentItem(self, item):
            pass

    class Home:
        def current_instance(self):
            return None

    class Launcher(QObject):
        def __init__(self):
            super().__init__()
            self.instance_list = InstanceList()
            self.home_panel = Home()
            self.ai_dock = None
            self.login_changes = 0

        def _on_login_changed(self):
            self.login_changes += 1

        def launch_selected_instance(self, instance):
            pass

    launcher = Launcher()
    shell = WorkspaceShell()
    track_window(qtbot, shell)
    shell.resize(1000, 700)
    shell.show()
    QTest.qWait(200)
    page = shell.create_page("AiSidebar.qml", _sidebar_properties(), name="aiSidebar")
    scene = AIFocusSidebarScene(shell, page, shell, launcher)
    shell.show_page(page)
    QTest.qWait(200)
    scene.set_launch_state("starting")

    assert scene.sessions is not None
    assert scene.sessions.property("launchText") == "启动中…"
    assert scene.width() == page.property("width")


def test_workspace_shell_side_panel_shrinks_workspace(qtbot, qapp):
    shell = WorkspaceShell()
    track_window(qtbot, shell)
    shell.resize(1000, 700)
    shell.show()
    QTest.qWait(200)
    area = shell.rootObject().findChild(QObject, "workspacePageArea")
    side = shell.create_side_page("DetailsEmpty.qml", {}, name="side")
    shell.set_side_panel(True, 360)
    QTest.qWait(200)

    assert side is not None
    assert side.property("width") == 360
    assert area.property("width") == shell.width() - 360
    shell.set_side_panel(False)
    QTest.qWait(100)
    assert area.property("width") == shell.width()


def test_workspace_shell_is_qquickview_and_routes_inline_notice(qtbot, qapp):
    from PySide6.QtQuick import QQuickView
    from launcher_app.ui.ui_notifications import inline_notice
    shell = WorkspaceShell()
    assert isinstance(shell, QQuickView)
    track_window(qtbot, shell)
    shell.resize(900, 600)
    shell.show()
    QTest.qWait(120)
    inline_notice(shell, "测试", "inline notice smoke")
    root = shell.rootObject()
    assert root.property("noticeVisible") is True
    assert root.property("noticeText") == "inline notice smoke"


def test_theme_refresh_updates_main_and_side_pages(qtbot, qapp):
    """自定义配色后主标签页与侧栏页(AI 聊天)的 colors 都必须跟随刷新。"""
    from PySide6.QtGui import QColor
    from launcher_app.ui.ui_style import refresh_theme
    from launcher_app.ui.ui_tokens import get_custom_colors, set_custom_colors

    shell = WorkspaceShell()
    track_window(qtbot, shell)
    shell.resize(900, 600)
    page = shell.create_page("DetailsEmpty.qml", {}, name="home")
    side = shell.create_side_page("DetailsEmpty.qml", {}, name="side")
    shell.show()
    QTest.qWait(150)
    previous = get_custom_colors()
    try:
        set_custom_colors({"accent": "#ff0000"})
        refresh_theme()
        qapp.processEvents()
        expected = QColor("#ff0000").name(QColor.NameFormat.HexArgb).lower()
        assert shell.rootObject().property("colors")["accent"].lower() == expected
        assert page.property("colors")["accent"].lower() == expected
        assert side.property("colors")["accent"].lower() == expected
    finally:
        set_custom_colors(previous)
        refresh_theme()
        qapp.processEvents()
