"""Header running status merges game and server into one label with detail tooltip."""
from PySide6.QtCore import QObject

from launcher_app.ui.frameless_titlebar import _title_bar_properties
from launcher_app.ui.workspace.sessions import SessionActions
from launcher_app.ui.workspace.quick_window import QuickWindow


def test_running_status_merges_game_and_server_labels(qtbot):
    view = QuickWindow("WorkspaceTitle.qml", _title_bar_properties("AMCL"))
    try:
        view.resize(1000, 50)
        view.show()
        qtbot.wait(60)
        root = view.rootObject()
        sync = SessionActions._sync_combined_status

        # Nothing running: single merged label and detail lists both.
        root.setProperty("gameActive", False)
        root.setProperty("serverActive", False)
        sync(object(), root)
        assert root.property("combinedText") == "尚未启动实例"
        hint = root.property("combinedHint")
        assert "尚未启动游戏" in hint and "尚未启动服务端" in hint
        assert root.property("combinedActive") is False

        # Only game running: show game status and still mention server in detail.
        root.setProperty("gameActive", True)
        root.setProperty("gameText", "已启动实例：生存包")
        root.setProperty("gameHint", "运行中的实例:\n生存包（PID 123）")
        sync(object(), root)
        assert root.property("combinedText") == "已启动实例：生存包"
        assert root.property("combinedActive") is True
        assert "PID 123" in root.property("combinedHint")
        assert "尚未启动服务端" in root.property("combinedHint")

        # Only one Status item is rendered by RunningStatus.
        status_root = root.findChild(QObject, "combinedStatus")
        assert status_root is not None
        assert status_root.property("text") == "已启动实例：生存包"
    finally:
        view.close()
        view.deleteLater()
