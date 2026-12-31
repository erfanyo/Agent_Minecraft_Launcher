import pytest
from PySide6.QtCore import QObject, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QWidget

from launcher_app.core.i18n import t
from launcher_app.servers.server_center import server_workspace_labels
from launcher_app.ui.workspace.instance_catalog import InstanceItem
from launcher_app.ui.workspace.quick_window import QuickWindow
from launcher_app.ui.version_home import AccountSurfaceController
from launcher_app.ui.version_home_qml import VersionHomeQml, VersionHomeScene

pytestmark = pytest.mark.ui


def test_version_home_shared_sections_and_instances(qtbot, qapp, request):
    home = VersionHomeQml()
    request.addfinalizer(home.deleteLater)
    home.resize(1000, 700)
    home.show()
    QTest.qWait(300)
    root = home.surface.rootObject()
    assert root.property("objectName") == "versionHome"
    assert home.tabs.currentIndex() == 0
    assert home.import_btn.text() == t("VERSION_HOME_IMPORT_MODPACK")

    inst = {"id": "demo", "name": "Demo", "base": "1.21.1", "loader": "fabric"}
    item = InstanceItem(inst["name"])
    item.setData(Qt.ItemDataRole.UserRole, inst)
    home.instance_list.addItem(item)
    home.instance_list.setCurrentItem(item)
    home.set_instance_count(1)
    QTest.qWait(250)
    assert home.current_instance() == inst
    assert home.launch_btn.isEnabled()
    assert home.tabs.tabText(0).endswith("(1)")

    home.storage_selector.rootObject().sectionRequested.emit(1)
    QTest.qWait(350)
    assert home.tabs.currentIndex() == 1
    assert home.server_center.isVisible()
    assert home.tabs.currentWidget() is home.server_center
    workspace = root.findChild(QObject, "server_workspace")
    assert workspace is not None and workspace.property("visible")
    assert home.import_btn.text() == t("服务端管理")

    home.tabs.setCurrentIndex(0)
    QTest.qWait(200)
    assert home.tabs.currentIndex() == 0
    assert not home.server_center.isVisible()
    assert home.import_btn.text() == t("VERSION_HOME_IMPORT_MODPACK")


def test_version_home_scene_controller_binds_external_root(qtbot, qapp, request):
    host = QWidget()
    qtbot.addWidget(host)
    view = QuickWindow("VersionHome.qml", {
        "accountLabels": AccountSurfaceController.account_labels(),
        "storageLabels": {"caption": t("存储路径:"), "remove": t('移除路径…')},
        "serverLabels": server_workspace_labels(),
        "emptyText": t("VERSION_HOME_NO_INSTANCE_SELECTED"),
    })
    request.addfinalizer(lambda: (view.close(), view.deleteLater()))
    view.show()
    scene = VersionHomeScene(host, view.rootObject(), view)
    QTest.qWait(200)
    assert scene.tabs.currentIndex() == 0
    assert scene.import_btn.text() == t("VERSION_HOME_IMPORT_MODPACK")
    root = view.rootObject()
    scene.storage_selector.rootObject().sectionRequested.emit(1)
    QTest.qWait(250)
    assert scene.tabs.currentIndex() == 1
    assert root.findChild(QObject, "server_workspace").property("visible")


def test_home_storage_remove_uses_inline_confirmation(qtbot, qapp, request):
    from unittest.mock import patch

    home = VersionHomeQml()
    request.addfinalizer(home.deleteLater)
    home.show()
    QTest.qWait(250)
    root = home.surface.rootObject()
    confirm_row = root.findChild(QObject, "storageRemoveConfirm")
    assert confirm_row is not None
    assert not confirm_row.property("visible")

    home.storage_selector.rootObject().removeRequested.emit()
    QTest.qWait(120)
    assert root.property("storageRemovePending") is True
    assert confirm_row.property("visible")
    assert root.property("storageRemovePrompt")

    root.findChild(QObject, "storageRemoveCancelButton").clicked.emit()
    QTest.qWait(120)
    assert root.property("storageRemovePending") is False
    assert not confirm_row.property("visible")

    history = ["E:/games/custom", "E:/games/other"]
    paused = {"game_dir": "E:/games/custom", "game_dirs_history": history}
    with patch("settings.load_settings", side_effect=lambda: dict(paused)), \
         patch("settings.save_settings") as save, \
         patch("paths.DEFAULT_GAME_DIR", "E:/games/default"), \
         patch("paths.set_game_dir") as switch:
        home.storage_selector.rootObject().removeRequested.emit()
        QTest.qWait(120)
        assert root.property("storageRemovePending") is True
        root.findChild(QObject, "storageRemoveConfirmButton").clicked.emit()
        QTest.qWait(150)
        assert root.property("storageRemovePending") is False
        assert save.call_args.args[0]["game_dir"] == "E:/games/other"
        switch.assert_called_once_with("E:/games/other")


def test_home_launch_confirm_row_emits_confirmed(qtbot, qapp, request):
    home = VersionHomeQml()
    request.addfinalizer(home.deleteLater)
    home.show()
    QTest.qWait(180)
    root = home.surface.rootObject()
    confirm_row = root.findChild(QObject, "launchConfirm")
    assert confirm_row is not None
    assert not confirm_row.property("visible")

    root.setProperty("launchConfirmPrompt", "已有游戏正在运行")
    root.setProperty("launchConfirmPending", True)
    QTest.qWait(80)
    assert confirm_row.property("visible")
    assert root.property("launchConfirmPrompt") == "已有游戏正在运行"

    seen = []
    home.launch_confirmed.connect(lambda: seen.append(True))
    root.findChild(QObject, "launchConfirmStart").clicked.emit()
    QTest.qWait(80)
    assert seen == [True]
    assert root.property("launchConfirmPending") is False

    root.setProperty("launchConfirmPending", True)
    QTest.qWait(50)
    root.findChild(QObject, "launchConfirmCancel").clicked.emit()
    QTest.qWait(50)
    assert root.property("launchConfirmPending") is False
    assert seen == [True]


def test_launch_with_running_instance_asks_inline():
    from types import SimpleNamespace
    from unittest.mock import Mock, patch
    from launcher_app.ui.workspace.sessions import SessionActions

    class Probe(SessionActions):
        pass

    probe = Probe()
    root = Mock()
    probe.selected_version = {"id": "demo", "type": "instance", "local": True}
    probe._launch_task = None
    probe._launch_preparation = None
    probe.download_tasks = SimpleNamespace(is_running=False)
    probe.running_games = SimpleNamespace(live=lambda procs: {123: "other"})
    probe.game_sessions = SimpleNamespace(running_processes={})
    probe.title_bar = SimpleNamespace(rootObject=lambda: Mock())
    probe.home_panel = SimpleNamespace(_root=root)

    with patch("launcher_app.ui.workspace.sessions.action_question",
               side_effect=AssertionError("should not open a dialog")):
        SessionActions.launch_selected(probe, _processes_checked=True)
    props = dict(call.args for call in root.setProperty.call_args_list)
    assert props["launchConfirmPending"] is True
    assert "demo" in props["launchConfirmPrompt"]


def test_home_instance_confirm_row_emits_confirmed(qtbot, qapp, request):
    home = VersionHomeQml()
    request.addfinalizer(home.deleteLater)
    home.show()
    QTest.qWait(180)
    root = home.surface.rootObject()
    confirm_row = root.findChild(QObject, "instanceConfirm")
    assert confirm_row is not None
    assert not confirm_row.property("visible")

    root.setProperty("instanceConfirmPrompt", "确定删除实例 one 吗?")
    root.setProperty("instanceConfirmPending", True)
    QTest.qWait(80)
    assert confirm_row.property("visible")

    seen = []
    home.instance_action_confirmed.connect(lambda: seen.append(True))
    root.findChild(QObject, "instanceConfirmDelete").clicked.emit()
    QTest.qWait(80)
    assert seen == [True]
    assert root.property("instanceConfirmPending") is False

    root.setProperty("instanceConfirmPending", True)
    QTest.qWait(50)
    root.findChild(QObject, "instanceConfirmCancel").clicked.emit()
    QTest.qWait(50)
    assert root.property("instanceConfirmPending") is False
    assert seen == [True]


def test_home_server_confirm_row_emits_confirmed(qtbot, qapp, request):
    home = VersionHomeQml()
    request.addfinalizer(home.deleteLater)
    home.show()
    QTest.qWait(180)
    root = home.surface.rootObject()
    confirm_row = root.findChild(QObject, "serverConfirm")
    assert confirm_row is not None
    assert not confirm_row.property("visible")

    root.setProperty("serverConfirmPrompt", "将强制结束 One（PID 42）")
    root.setProperty("serverConfirmPending", True)
    QTest.qWait(80)
    assert confirm_row.property("visible")

    seen = []
    home.server_force_stop_confirmed.connect(lambda: seen.append(True))
    root.findChild(QObject, "serverConfirmForceStop").clicked.emit()
    QTest.qWait(80)
    assert seen == [True]
    assert root.property("serverConfirmPending") is False

    root.setProperty("serverConfirmPending", True)
    QTest.qWait(50)
    root.findChild(QObject, "serverConfirmCancel").clicked.emit()
    QTest.qWait(50)
    assert root.property("serverConfirmPending") is False
    assert seen == [True]


def test_home_setup_confirm_row_emits_confirmed(qtbot, qapp, request):
    home = VersionHomeQml()
    request.addfinalizer(home.deleteLater)
    home.show()
    QTest.qWait(180)
    root = home.surface.rootObject()
    confirm_row = root.findChild(QObject, "setupConfirm")
    assert confirm_row is not None
    assert not confirm_row.property("visible")

    root.setProperty("setupConfirmPrompt", "一键配置 · demo\n\n自动下载安装吗?")
    root.setProperty("setupConfirmPending", True)
    QTest.qWait(80)
    assert confirm_row.property("visible")

    seen = []
    home.command_setup_confirmed.connect(lambda: seen.append(True))
    root.findChild(QObject, "setupConfirmStart").clicked.emit()
    QTest.qWait(80)
    assert seen == [True]
    assert root.property("setupConfirmPending") is False

    root.setProperty("setupConfirmPending", True)
    QTest.qWait(50)
    root.findChild(QObject, "setupConfirmCancel").clicked.emit()
    QTest.qWait(50)
    assert root.property("setupConfirmPending") is False
    assert seen == [True]


def test_home_instance_rename_inline_input(qtbot, qapp, request):
    home = VersionHomeQml()
    request.addfinalizer(home.deleteLater)
    home.show()
    QTest.qWait(180)
    root = home.surface.rootObject()
    row = root.findChild(QObject, "instanceRename")
    assert row is not None
    assert not row.property("visible")
    root.setProperty("renamePrompt", "新名称")
    root.setProperty("renameValue", "Old")
    root.setProperty("renamePending", True)
    QTest.qWait(80)
    assert row.property("visible")
    seen = []
    home.instance_rename_confirmed.connect(seen.append)
    root.findChild(QObject, "instanceRenameConfirm").clicked.emit()
    QTest.qWait(80)
    assert seen == ["Old"]
    assert root.property("renamePending") is False
    root.setProperty("renamePending", True)
    QTest.qWait(50)
    root.findChild(QObject, "instanceRenameCancel").clicked.emit()
    QTest.qWait(50)
    assert root.property("renamePending") is False
    assert seen == ["Old"]


def test_home_cloud_link_inline_input(qtbot, qapp, request):
    home = VersionHomeQml()
    request.addfinalizer(home.deleteLater)
    home.show()
    QTest.qWait(180)
    root = home.surface.rootObject()
    row = root.findChild(QObject, "cloudLinkInput")
    assert row is not None
    assert not row.property("visible")
    root.setProperty("cloudLinkPrompt", "从网盘链接导入")
    root.setProperty("cloudLinkValue", "https://pan.example/s/1")
    root.setProperty("cloudLinkPending", True)
    QTest.qWait(80)
    assert row.property("visible")
    seen = []
    home.cloud_link_confirmed.connect(seen.append)
    root.findChild(QObject, "cloudLinkConfirm").clicked.emit()
    QTest.qWait(80)
    assert seen == ["https://pan.example/s/1"]
    assert root.property("cloudLinkPending") is False
    root.setProperty("cloudLinkPending", True)
    QTest.qWait(50)
    root.findChild(QObject, "cloudLinkCancel").clicked.emit()
    QTest.qWait(50)
    assert root.property("cloudLinkPending") is False
    assert seen == ["https://pan.example/s/1"]


def test_home_pack_import_inline_prompts(qtbot, qapp, request):
    home = VersionHomeQml()
    request.addfinalizer(home.deleteLater)
    home.show()
    QTest.qWait(180)
    root = home.surface.rootObject()
    text_row = root.findChild(QObject, "packImportTextInput")
    choice_row = root.findChild(QObject, "packImportChoiceInput")
    assert text_row is not None and choice_row is not None
    assert not text_row.property("visible") and not choice_row.property("visible")
    root.setProperty("packImportPrompt", "该整合包没有清单,请填游戏版本")
    root.setProperty("packImportTextValue", "1.20.1")
    root.setProperty("packImportTextPending", True)
    QTest.qWait(80)
    assert text_row.property("visible")
    seen_text = []
    home.pack_import_text_confirmed.connect(seen_text.append)
    root.findChild(QObject, "packImportTextConfirm").clicked.emit()
    QTest.qWait(80)
    assert seen_text == ["1.20.1"]
    assert root.property("packImportTextPending") is False
    root.setProperty("packImportChoicePrompt", "加载器(可选,跳过=原版):")
    root.setProperty("packImportChoices", [{"key": "fabric", "label": "fabric"},
                                           {"key": "forge", "label": "forge"}])
    root.setProperty("packImportChoicePending", True)
    QTest.qWait(80)
    assert choice_row.property("visible")
    seen_choice = []
    home.pack_import_choice_chosen.connect(seen_choice.append)
    flow = choice_row.findChild(QObject, "choiceOptionsFlow")
    option = next(item for item in flow.childItems()
                  if item.objectName() == "packImportChoiceOption0")
    option.clicked.emit()
    QTest.qWait(80)
    assert seen_choice == ["fabric"]
    assert root.property("packImportChoicePending") is False
    root.setProperty("packImportChoicePending", True)
    QTest.qWait(50)
    root.findChild(QObject, "packImportChoiceCancel").clicked.emit()
    QTest.qWait(50)
    assert root.property("packImportChoicePending") is False
    assert seen_choice == ["fabric", ""]


def test_home_server_prompt_inline_inputs(qtbot, qapp, request):
    home = VersionHomeQml()
    request.addfinalizer(home.deleteLater)
    home.show()
    QTest.qWait(180)
    root = home.surface.rootObject()
    text_row = root.findChild(QObject, "serverPromptTextInput")
    choice_row = root.findChild(QObject, "serverPromptChoiceInput")
    assert text_row is not None and choice_row is not None
    assert not text_row.property("visible") and not choice_row.property("visible")
    root.setProperty("serverPrompt", "Minecraft 版本：")
    root.setProperty("serverTextValue", "1.20.1")
    root.setProperty("serverPromptTextPending", True)
    QTest.qWait(80)
    assert text_row.property("visible")
    seen_text = []
    home.server_prompt_text_confirmed.connect(seen_text.append)
    root.findChild(QObject, "serverPromptTextConfirm").clicked.emit()
    QTest.qWait(80)
    assert seen_text == ["1.20.1"]
    assert root.property("serverPromptTextPending") is False
    root.setProperty("serverChoicePrompt", "无法自动确认加载器，请选择：")
    root.setProperty("serverChoices", [{"key": "fabric", "label": "fabric"},
                                       {"key": "forge", "label": "forge"}])
    root.setProperty("serverPromptChoicePending", True)
    QTest.qWait(80)
    assert choice_row.property("visible")
    seen_choice = []
    home.server_prompt_choice_chosen.connect(seen_choice.append)
    flow = choice_row.findChild(QObject, "choiceOptionsFlow")
    option = next(item for item in flow.childItems()
                  if item.objectName() == "serverPromptChoiceOption0")
    option.clicked.emit()
    QTest.qWait(80)
    assert seen_choice == ["fabric"]
    assert root.property("serverPromptChoicePending") is False
    root.setProperty("serverPromptChoicePending", True)
    QTest.qWait(50)
    root.findChild(QObject, "serverPromptChoiceCancel").clicked.emit()
    QTest.qWait(50)
    assert seen_choice == ["fabric", ""]


def test_home_import_review_inline_confirm(qtbot, qapp, request):
    home = VersionHomeQml()
    request.addfinalizer(home.deleteLater)
    home.show()
    QTest.qWait(180)
    root = home.surface.rootObject()
    row = root.findChild(QObject, "importReviewConfirm")
    assert row is not None and not row.property("visible")
    root.setProperty("importReviewMessage", "检测到告警...\n确认导入吗？")
    root.setProperty("importReviewPending", True)
    QTest.qWait(80)
    assert row.property("visible")
    seen = []
    home.import_review_confirmed.connect(lambda: seen.append(True))
    root.findChild(QObject, "importReviewConfirmYes").clicked.emit()
    QTest.qWait(80)
    assert seen == [True] and root.property("importReviewPending") is False
    root.setProperty("importReviewPending", True)
    QTest.qWait(50)
    root.findChild(QObject, "importReviewConfirmCancel").clicked.emit()
    QTest.qWait(50)
    assert root.property("importReviewPending") is False
    assert seen == [True]


def test_home_smart_source_choice_inline(qtbot, qapp, request):
    home = VersionHomeQml()
    request.addfinalizer(home.deleteLater)
    home.show()
    QTest.qWait(180)
    root = home.surface.rootObject()
    row = root.findChild(QObject, "smartSourceChoiceInput")
    assert row is not None and not row.property("visible")
    root.setProperty("smartSourceChoicePrompt", "选择整合包来源。")
    root.setProperty("smartSourceChoices", [{"key": "file", "label": "选择压缩包"},
                                            {"key": "folder", "label": "选择文件夹"}])
    root.setProperty("smartSourceChoicePending", True)
    QTest.qWait(80)
    assert row.property("visible")
    seen = []
    home.smart_source_choice_chosen.connect(seen.append)
    flow = row.findChild(QObject, "choiceOptionsFlow")
    option = next(item for item in flow.childItems()
                  if item.objectName() == "smartSourceChoiceOption1")
    option.clicked.emit()
    QTest.qWait(80)
    assert seen == ["folder"]
    assert root.property("smartSourceChoicePending") is False
    root.setProperty("smartSourceChoicePending", True)
    QTest.qWait(50)
    root.findChild(QObject, "smartSourceChoiceCancel").clicked.emit()
    QTest.qWait(50)
    assert seen == ["folder", ""]


def test_home_system_confirm_inline(qtbot, qapp, request):
    home = VersionHomeQml()
    request.addfinalizer(home.deleteLater)
    home.show()
    QTest.qWait(180)
    root = home.surface.rootObject()
    row = root.findChild(QObject, "systemConfirm")
    assert row is not None and not row.property("visible")
    root.setProperty("systemConfirmPrompt", "游戏异常退出，要自动重启吗？")
    root.setProperty("systemConfirmConfirmLabel", "重启")
    root.setProperty("systemConfirmCancelLabel", "取消")
    root.setProperty("systemConfirmPending", True)
    QTest.qWait(80)
    assert row.property("visible")
    seen = []
    home.system_confirm_decided.connect(lambda accepted, checked: seen.append((accepted, checked)))
    root.findChild(QObject, "systemConfirmYes").clicked.emit()
    QTest.qWait(80)
    assert seen == [(True, False)] and root.property("systemConfirmPending") is False
    root.setProperty("systemConfirmPending", True)
    QTest.qWait(50)
    root.findChild(QObject, "systemConfirmCancel").clicked.emit()
    QTest.qWait(50)
    assert seen == [(True, False), (False, False)] and root.property("systemConfirmPending") is False
    root.setProperty("systemConfirmOptionText", "以后不再提醒")
    root.setProperty("systemConfirmPending", True)
    QTest.qWait(50)
    option = row.findChild(QObject, "optionCheck")
    assert option is not None and option.property("visible")
    option.setProperty("checked", True)
    root.findChild(QObject, "systemConfirmYes").clicked.emit()
    QTest.qWait(50)
    assert seen[-1] == (True, True)
    root.setProperty("systemConfirmPending", True)
    QTest.qWait(50)
    assert option.property("checked") is False
    root.setProperty("systemConfirmSingleAction", True)
    root.setProperty("systemConfirmPending", False)
    QTest.qWait(30)
    root.setProperty("systemConfirmPending", True)
    QTest.qWait(50)
    assert not root.findChild(QObject, "systemConfirmCancel").property("visible")


def test_home_system_choice_inline(qtbot, qapp, request):
    home = VersionHomeQml()
    request.addfinalizer(home.deleteLater)
    home.show()
    QTest.qWait(180)
    root = home.surface.rootObject()
    row = root.findChild(QObject, "systemChoiceInput")
    assert row is not None and not row.property("visible")
    root.setProperty("systemChoicePrompt", "安装到哪个世界？")
    root.setProperty("systemChoiceChoices", [{"key": "World 1", "label": "World 1"},
                                              {"key": "World 2", "label": "World 2"}])
    root.setProperty("systemChoicePending", True)
    QTest.qWait(80)
    assert row.property("visible")
    seen = []
    home.system_choice_chosen.connect(seen.append)
    flow = row.findChild(QObject, "choiceOptionsFlow")
    option = next(item for item in flow.childItems()
                  if item.objectName() == "systemChoiceOption0")
    option.clicked.emit()
    QTest.qWait(80)
    assert seen == ["World 1"]
    assert root.property("systemChoicePending") is False
    root.setProperty("systemChoicePending", True)
    QTest.qWait(50)
    root.findChild(QObject, "systemChoiceCancel").clicked.emit()
    QTest.qWait(50)
    assert seen == ["World 1", ""]


def test_scene_account_microsoft_login_uses_qobject_host_bridge(monkeypatch):
    """The pure-Python account card in the shared scene must not be a QObject parent."""
    from launcher_app.ui import version_home
    from launcher_app.ui.version_home_qml import _AccountCardQml

    class DummySignal:
        def connect(self, _slot):
            pass

    class FakeForm:
        copyRequested = DummySignal()
        openUrl = DummySignal()

        def setProperty(self, _name, _value):
            pass

    class FakeDialog:
        def __init__(self, *_args, **_kwargs):
            self.content = FakeForm()
            self.visibleChanged = DummySignal()

        def setFlag(self, *_args):
            pass

        def exec(self):
            return 0

        def close(self, *_args):
            pass

        def deleteLater(self):
            pass

    class FakeAuth:
        def cancel(self):
            pass

    class DummyThread:
        def __init__(self, *_args, **_kwargs):
            pass

        def start(self):
            pass

    monkeypatch.setattr(version_home, "QuickDialog", FakeDialog)
    monkeypatch.setattr("launcher_app.core.microsoft_auth.MsAuth", FakeAuth)
    monkeypatch.setattr(version_home.threading, "Thread", DummyThread)

    host = QObject()
    card = object.__new__(_AccountCardQml)
    card.host = host
    assert not hasattr(card, "isWidgetType")
    assert not hasattr(card, "destroyed")
    card._account_action("addOnline", "")
    # Flush the bridge.deleteLater() scheduled at the end of the login flow
    # before the QObject host from this test goes out of scope.
    host.destroyed.disconnect()
    QTest.qWait(30)


def test_account_inline_editor_overlays_instance_card_without_resizing(qtbot, qapp, request):
    home = VersionHomeQml()
    request.addfinalizer(home.deleteLater)
    home.resize(1000, 700)
    home.show()
    QTest.qWait(220)
    root = home.surface.rootObject()
    card = root.findChild(QObject, "account_card")
    selection = root.findChild(QObject, "instance_card")
    overlay = card.findChild(QObject, "accountEditorOverlay")
    assert card is not None and selection is not None and overlay is not None
    assert card.height() == 190
    assert not overlay.isVisible()

    card.setProperty("offlineEditorMode", "removeOnline")
    card.setProperty("offlineEditorVisible", True)
    QTest.qWait(80)
    assert card.height() == 190
    assert overlay.isVisible()
    assert overlay.y() >= card.height()
    assert card.property("z") > selection.property("z")


def test_account_menu_button_opens_and_closes_by_touch(qtbot, qapp, request):
    from PySide6.QtCore import QPointF

    home = VersionHomeQml()
    request.addfinalizer(home.deleteLater)
    home.resize(1000, 700)
    home.show()
    QTest.qWait(220)
    root = home.surface.rootObject()
    def descendants(item):
        for child in item.childItems():
            yield child
            yield from descendants(child)

    arrow = next(item for item in descendants(root)
                 if item.objectName() == "accountMenuButton")
    menu = root.findChild(QObject, "accountMenu")
    assert menu is not None
    center = arrow.mapToScene(QPointF(arrow.width() / 2, arrow.height() / 2)).toPoint()
    device = QTest.createTouchDevice()

    def tap():
        QTest.touchEvent(home, device).press(0, center).commit()
        QTest.qWait(30)
        QTest.touchEvent(home, device).release(0, center).commit()
        QTest.qWait(120)

    tap()
    assert menu.property("opened") is True
    tap()
    assert menu.property("opened") is False
    QTest.mouseClick(home, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, center)
    QTest.qWait(180)
    assert menu.property("opened") is True
    QTest.mouseClick(home, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, center)
    QTest.qWait(180)
    assert menu.property("opened") is False
