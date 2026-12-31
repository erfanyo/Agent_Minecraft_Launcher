"""In-scene guide overlay works directly inside a QQuickView scene graph."""
from PySide6.QtCore import QRect

from launcher_app.ui.guide_overlay import _SceneGuideOverlay
from launcher_app.ui.workspace.quick_window import QuickWindow


def test_scene_guide_overlay_embeds_in_qml_scene(qtbot):
    view = QuickWindow("WorkspaceShell.qml")
    try:
        view.resize(800, 600)
        view.show()
        qtbot.wait(80)
        overlay = _SceneGuideOverlay(view)
        try:
            assert overlay._item is not None
            assert overlay._item.parentItem() is view.contentItem()
            assert overlay._item.property("visible") is False
            assert int(overlay._item.property("z")) >= 1000

            overlay.show()
            overlay.show_step(QRect(10, 20, 100, 40), "below", "测试步骤", True, False)
            qtbot.wait(30)
            assert overlay._item.property("visible") is True
            assert overlay._target_rect == QRect(10, 20, 100, 40)
            assert overlay._item.property("message") == "测试步骤"
        finally:
            overlay.deleteLater()
        assert overlay._item is None
    finally:
        view.close()
        view.deleteLater()
