"""Native Quick skill switches and external MCP client editing."""
from pathlib import Path
from unittest.mock import patch

from PySide6.QtCore import QObject, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from launcher_app.extensions.skill_manager import SkillManagerDialog


class ManagerProbe:
    def __init__(self, clients):
        self.settings = {"mcp_clients": clients}
        self.toggles = []

    def list(self):
        return [
            {"id": "crash", "name": "崩溃诊断", "description": "读取崩溃线索",
             "category": "诊断", "enabled": True, "source": "builtin"},
            {"id": "custom", "name": "自定义技能", "description": "插件注册",
             "category": "实验", "enabled": False, "source": "custom"},
        ]

    def set_enabled(self, key, enabled):
        self.toggles.append((key, enabled))


CLIENTS = [
    {"name": "local", "transport": "http", "url": "http://127.0.0.1:8766/mcp"},
    {"name": "wiki", "transport": "stdio", "command": ["uvx", "mc-wiki-mcp"]},
]


def make_dialog():
    manager = ManagerProbe(CLIENTS)
    with patch("settings.load_settings", return_value={"mcp_clients": CLIENTS}):
        dialog = SkillManagerDialog(manager)
    return manager, dialog


def close_dialog(dialog):
    dialog.close()
    dialog.deleteLater()


def client_rows(root):
    rows = root.property("mcpClients")
    return rows.toVariant() if hasattr(rows, "toVariant") else rows


def test_skill_switch_and_mcp_editing_share_native_dialog(qapp):
    manager, dialog = make_dialog()
    try:
        dialog.show()
        QTest.qWait(80)
        root = dialog.content
        root.toggle.emit("custom", True)
        assert manager.toggles == [("custom", True)]

        root.findChild(QObject, "mcpTab").click()
        assert root.property("currentTab") == 1
        root.updateClient(0, "target", "http://127.0.0.1:9000/mcp")
        assert root.property("clientsDirty")
        with patch("settings.update_setting") as update:
            root.findChild(QObject, "saveClients").click()
        update.assert_called_once_with("mcp_clients", [
            {"name": "local", "transport": "http", "url": "http://127.0.0.1:9000/mcp"},
            CLIENTS[1],
        ])
        assert manager.settings["mcp_clients"][0]["url"].endswith(":9000/mcp")
        assert not root.property("clientsDirty")
        assert "下次 AI 请求" in root.property("clientStatus")

        root.addClient()
        assert client_rows(root)[-1]["transport"] == "http"
        root.removeClient(2)
        assert len(client_rows(root)) == 2
    finally:
        close_dialog(dialog)


def test_invalid_mcp_row_stays_unsaved(qapp):
    manager, dialog = make_dialog()
    try:
        root = dialog.content
        rows = client_rows(root)
        rows[0]["target"] = "file:///tmp/mcp"
        with patch("settings.update_setting") as update:
            assert not dialog.save_clients(rows)
        update.assert_not_called()
        assert "HTTP 地址无效" in root.property("clientStatus")
        assert manager.settings["mcp_clients"] == CLIENTS
    finally:
        close_dialog(dialog)


def test_skill_mcp_layout_and_visual_artifacts(qapp, request):
    _manager, dialog = make_dialog()
    try:
        folder = Path(request.config.getoption("--ui-artifacts")) / "skill-mcp"
        folder.mkdir(parents=True, exist_ok=True)
        dialog.resize(640, 540)
        dialog.show()
        QTest.qWait(100)
        assert dialog.grabWindow().save(str(folder / "skills.png"))
        root = dialog.content
        root.findChild(QObject, "mcpTab").click()
        QTest.qWait(80)
        assert dialog.grabWindow().save(str(folder / "mcp.png"))
        dialog.resize(480, 560)
        QTest.qWait(80)
        repeater = root.findChild(QObject, "mcpClientRepeater")
        assert repeater.property("count") == 2
        assert root.property("width") <= dialog.width()
        assert dialog.grabWindow().save(str(folder / "mcp-narrow.png"))
    finally:
        close_dialog(dialog)


def test_embedded_skill_mcp_narrow_layout_and_shared_controller(qtbot, qapp, request):
    from launcher_app.ai.chat_view import ChatView
    from launcher_app.extensions.skill_manager import SkillPanelController

    view = ChatView()
    request.addfinalizer(lambda s=view: (s.close(), s.deleteLater(), QApplication.processEvents()))
    view.resize(300, 560)
    view.show()
    QTest.qWait(120)
    root = view.rootObject()
    root.setCurrentIndex(3)
    form = root.findChild(QObject, "skillsMcp")
    manager = ManagerProbe(CLIENTS)
    with patch("settings.load_settings", return_value={"mcp_clients": CLIENTS}):
        controller = SkillPanelController(manager, form, view)
    changes = []
    controller.changed.connect(lambda: changes.append(True))
    qapp.processEvents()

    assert root.currentIndex() == 3 and form.property("embedded")
    assert form.findChild(QObject, "skillsTab").property("selected")
    form.toggle.emit("custom", True)
    assert manager.toggles == [("custom", True)] and changes == [True]

    form.findChild(QObject, "mcpTab").click()
    QTest.qWait(120)
    repeater = form.findChild(QObject, "mcpClientRepeater")
    assert repeater.property("count") == 2
    assert repeater.parent().property("width") >= 200
    assert form.findChild(QObject, "mcpTab").property("selected")

    form.updateClient(0, "target", "http://127.0.0.1:9000/mcp")
    with patch("settings.update_setting") as update:
        form.findChild(QObject, "saveClients").click()
    update.assert_called_once()
    assert manager.settings["mcp_clients"][0]["url"].endswith(":9000/mcp")
    assert not form.property("clientsDirty") and len(changes) == 2

    folder = Path(request.config.getoption("--ui-artifacts")) / "skill-mcp"
    folder.mkdir(parents=True, exist_ok=True)
    assert view.grab().save(str(folder / "embedded-mcp-narrow.png"))
    dismissed = []
    form.dismiss.connect(lambda: dismissed.append(True))
    form.dismiss.emit()
    assert dismissed == [True]


def test_hidden_skills_page_does_not_steal_escape(qtbot, qapp, request):
    from launcher_app.ai.chat_view import ChatView

    view = ChatView()
    request.addfinalizer(lambda s=view: (s.close(), s.deleteLater(), QApplication.processEvents()))
    view.resize(300, 560)
    view.show()
    QTest.qWait(120)
    root = view.rootObject()
    form = root.findChild(QObject, "skillsMcp")
    dismissed = []
    form.dismiss.connect(lambda: dismissed.append(True))
    view.activateWindow()
    view.setFocus()
    QTest.qWait(80)

    for page in (0, 1, 4):
        root.setCurrentIndex(page)
        QTest.qWait(60)
        QTest.keyClick(view, Qt.Key_Escape)
        qapp.processEvents()
    assert dismissed == []

    root.setCurrentIndex(3)
    QTest.qWait(80)
    QTest.keyClick(view, Qt.Key_Escape)
    qapp.processEvents()
    assert dismissed == [True]
