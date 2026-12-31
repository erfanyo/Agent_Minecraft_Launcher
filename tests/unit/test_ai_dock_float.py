"""Floating AI dock keeps a usable drag handle and can re-dock."""
import os
import threading
import unittest
import pytest

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from PySide6.QtCore import Qt, QPoint, QPointF
from PySide6.QtGui import QColor, QImage, QPixmap
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDockWidget, QMainWindow, QVBoxLayout, QWidget, QPushButton

from tests.unit.legacy_ai_dock import AIChatDock, _DockHeader
from main import MainWindow
from launcher_app.ui.workspace.shared_wallpaper import SharedWallpaperSurface


class FloatingDockTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.existing_windows = set(self.app.topLevelWidgets())

    def tearDown(self):
        from PySide6.QtCore import QCoreApplication, QEvent
        for window in self.app.topLevelWidgets():
            if window not in self.existing_windows:
                window.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)

    def test_shared_wallpaper_recreates_layer_deleted_with_quick_window(self):
        from shiboken6 import delete, isValid
        surface = SharedWallpaperSurface("ChatBackdrop.qml", {})
        surface.resize(240, 160)
        surface.show()
        pixmap = QPixmap(320, 200)
        pixmap.fill(QColor("red"))
        surface.set_shared_view(pixmap, 0, 0, 0)
        old_layer = surface.wallpaper
        delete(old_layer)
        self.assertFalse(isValid(old_layer))

        # A dock re-parent can destroy the old Quick contentItem before the next
        # wallpaper refresh. This must not dereference the stale Python wrapper.
        surface.set_shared_view(pixmap, 12, 8, 0)
        self.assertIsNot(surface.wallpaper, old_layer)
        self.assertTrue(isValid(surface.wallpaper))
        self.assertTrue(surface.wallpaper.isVisible())
        self.assertEqual(surface.wallpaper.sample.x(), 12)

        delete(surface.wallpaper)
        surface.clear()  # Clearing must not resurrect a layer just to hide it.
        self.assertFalse(isValid(surface.wallpaper))
        surface.close()

    def test_shared_wallpaper_clamps_at_canvas_edges(self):
        surface = SharedWallpaperSurface("ChatBackdrop.qml", {})
        surface.resize(3, 3)
        surface.show()
        wallpaper = QPixmap(8, 4)
        wallpaper.fill(QColor("red"))
        surface.set_shared_view(wallpaper, 10, 3, 0)
        self.assertEqual(surface.wallpaper.sample.topLeft(), QPointF(5, 1))
        self.assertFalse(surface.tiles_wallpaper)
        surface.set_shared_view(wallpaper, -20, -10, 0)
        self.assertEqual(surface.wallpaper.sample.topLeft(), QPointF(0, 0))
        surface.close()

    def test_wayland_float_uses_native_titlebar_and_restores_controls(self):
        class Probe(AIChatDock):
            _is_wayland = staticmethod(lambda: True)

            def __init__(self, main):
                QWidget.__init__(self, main)
                self.main = main
                self._floating = False
                self._features = QDockWidget.DockWidgetFeature.NoDockWidgetFeatures
                self._docked_width = 360
                self._widget = None
                self.body_layout = QVBoxLayout(self)
                from launcher_app.ai.chat_workspace import ChatWorkspace
                self._container = ChatWorkspace()
                self.tabs = self._container.rootObject()
                # QQuickView 内容经 createWindowContainer 嵌入 QWidget 布局。
                self._container_widget = QWidget.createWindowContainer(self._container)
                self.setWidget(self._container_widget)
                self._dock_header = _DockHeader(self, self.tabs, self._container)
                self.topLevelChanged.connect(self._on_floating_changed)

        main = QMainWindow()
        main.setCentralWidget(QWidget())
        dock = Probe(main)
        main.show()
        dock.show()
        dock.setFloating(True)
        self.app.processEvents()
        self.assertIs(dock.widget(), dock._container_widget)
        self.assertIs(dock._dock_header.view, dock._container)
        self.assertEqual(dock._dock_header.height(), 58)
        self.assertFalse(dock.windowFlags() & Qt.WindowType.FramelessWindowHint)
        # A single Quick scene must not change native stacking across reparenting.
        self.assertFalse(dock._container.testAttribute(Qt.WidgetAttribute.WA_AlwaysStackOnTop))
        self.assertEqual(dock._container.rootObject().property("pageTop"), 58)
        self.assertTrue(int(dock.features()) & 2)
        dock.setFloating(False)
        self.app.processEvents()
        self.assertIs(dock.widget(), dock._container_widget)
        self.assertFalse(dock._container.testAttribute(Qt.WidgetAttribute.WA_AlwaysStackOnTop))
        self.assertEqual(dock._dock_header.height(), 58)
        self.assertEqual(dock._container.rootObject().property("pageTop"), 58)
        main.close()

    def test_main_window_shared_ai_side_panel_preserves_live_chat_across_ai_mode(self):
        from launcher_app.ui.ui_anim import is_animations_enabled, set_animations_enabled
        animations = is_animations_enabled()
        set_animations_enabled(False)
        previous_center = getattr(self.app, '_amcl_task_center', None)
        window = MainWindow()
        window._save_window_geometry = lambda: None
        try:
            window.setGeometry(40, 40, 1100, 780)
            window.show()
            dock = window.ai_dock
            scene = dock.history
            log = window.log_view
            self.assertNotIsInstance(dock, QDockWidget)
            self.assertTrue(getattr(dock, "_embedded_ai", False))
            side = window.workspace_shell.rootObject()
            dock.input.setText("保留草稿")
            window.open_chat_window()
            QTest.qWait(100)
            self.assertTrue(dock.isFloating())
            self.assertFalse(side.property("sidePanelVisible"))
            self.assertIs(dock.history, scene)
            self.assertEqual(dock.input.text(), "保留草稿")

            window._finish_ai_focus_mode(True)
            QTest.qWait(100)
            self.assertFalse(dock.isFloating())
            self.assertTrue(window._ai_focus_mode)
            self.assertIs(window.main_tabs.currentWidget(), window.ai_focus_sidebar)
            self.assertTrue(side.property("sidePanelVisible"))
            self.assertIs(dock.history, scene)
            self.assertIs(window.log_view, log)
            self.assertEqual(dock.input.text(), "保留草稿")

            window._finish_ai_focus_mode(False)
            QTest.qWait(100)
            self.assertFalse(window._ai_focus_mode)
            self.assertIs(dock.history, scene)
            self.assertIs(window.log_view, log)
            self.assertEqual(dock.input.text(), "保留草稿")
        finally:
            center = window.task_center
            window.close()
            center.shutdown()
            self.app.removeEventFilter(center)
            self.app.aboutToQuit.disconnect(center.shutdown)
            if getattr(self.app, '_amcl_task_center', None) is center:
                if previous_center is None:
                    del self.app._amcl_task_center
                else:
                    self.app._amcl_task_center = previous_center
            set_animations_enabled(animations)

    def test_shared_ai_scene_drag_header_detaches_and_reattaches(self):
        previous_center = getattr(self.app, '_amcl_task_center', None)
        window = MainWindow()
        window._save_window_geometry = lambda: None
        try:
            window.setGeometry(40, 40, 1100, 780)
            window.show()
            QTest.qWait(120)
            dock = window.ai_dock
            dock.show()
            QTest.qWait(80)
            root = dock.rootObject()
            self.assertTrue(root.property("windowChrome"))
            self.assertFalse(dock.isFloating())
            self.assertIs(root.window(), window)
            self.assertTrue(window.geometry().contains(dock._default_floating_geometry()))
            dock._scene_drag_started(QPointF(20, 20))
            dock._scene_drag_moved(QPointF(80, 90))
            QTest.qWait(40)
            self.assertTrue(dock.isFloating())
            self.assertIs(root.window(), dock._floating_window)
            self.assertTrue(dock._scene_tasks.property("visible"))
            self.assertFalse(window.workspace_shell.rootObject().property("sidePanelVisible"))
            dock._scene_drag_finished()
            QTest.qWait(20)
            self.assertTrue(dock.isFloating())
            self.assertTrue(dock._floating_window.isVisible())
            dock.setFloating(False)
            QTest.qWait(40)
            self.assertFalse(dock.isFloating())
            self.assertIs(root.window(), window)
            self.assertTrue(dock._scene_tasks.property("visible"))
            self.assertTrue(window.workspace_shell.rootObject().property("sidePanelVisible"))
        finally:
            center = window.task_center
            window.close()
            center.shutdown()
            self.app.removeEventFilter(center)
            self.app.aboutToQuit.disconnect(center.shutdown)
            if getattr(self.app, '_amcl_task_center', None) is center:
                if previous_center is None:
                    del self.app._amcl_task_center
                else:
                    self.app._amcl_task_center = previous_center

    def test_xcb_floating_header_moves_with_pointer(self):
        from launcher_app.ai.chat_workspace import ChatWorkspace
        main = QMainWindow()
        dock = QDockWidget("AI 助手", main)
        view = ChatWorkspace()
        # createWindowContainer owns the wrapped view; closing main tears it down.
        dock.setWidget(QWidget.createWindowContainer(view))
        tabs = view.rootObject()
        header = _DockHeader(dock, tabs, view)
        dock.topLevelChanged.connect(header.update_floating_state)
        main.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, dock)
        main.show()
        dock.setFloating(True)
        self.app.processEvents()
        header._use_pointer_drag = lambda: True

        dock.resize(660, 260)
        header.update_floating_state(True)
        self.app.processEvents()
        grip = header.drag_handle
        point = grip.mapToScene(QPointF(grip.width() / 2, grip.height() / 2)).toPoint()
        original = dock.pos()
        QTest.mousePress(view, Qt.LeftButton, pos=point)
        self.assertIsNotNone(header._drag_offset)
        QTest.mouseMove(view, point + QPoint(12, 6))
        self.assertEqual(dock.pos(), original + QPoint(12, 6))
        QTest.mouseRelease(view, Qt.LeftButton, pos=point)
        self.assertIsNone(header._drag_offset)

        original = dock.pos()
        header._begin_drag(QPointF(450, 300))
        header._move_drag(QPointF(490, 322))
        self.assertEqual(dock.pos(), original + QPoint(40, 22))
        header._finish_drag()
        self.assertIsNone(header._drag_offset)

        for edge_x in (main.frameGeometry().left(), main.frameGeometry().right()):
            edge = QPoint(edge_x, main.frameGeometry().center().y())
            header._begin_drag(QPointF(450, 300))
            header._move_drag(QPointF(edge))
            header._finish_drag()
            self.app.processEvents()
            self.assertTrue(dock.isFloating())
        main.close()

    def test_embedded_connection_autosaves_without_modal_dialog(self):
        from unittest.mock import patch

        previous_center = getattr(self.app, '_amcl_task_center', None)
        window = MainWindow()
        window._save_window_geometry = lambda: None
        try:
            dock = window.ai_dock
            with patch("launcher_app.ai.assistant.save_settings") as save:
                dock.open_settings()
                self.assertEqual(dock.tabs.currentIndex(), 4)
                self.assertIsNone(QApplication.modalWindow())
                form = dock.connection_form
                form.setProperty("baseUrlText", "https://example.invalid/v1")
                form.setProperty("modelName", "native-check")
                form.edited.emit()
                self.assertEqual(window.settings["ai_cloud_base_url"], "https://example.invalid/v1")
                self.assertEqual(window.settings["ai_cloud_model"], "native-check")
                self.assertEqual(window.settings_center.settings["ai_cloud_model"], "native-check")
                save.assert_called()
                form.dismiss.emit()
                self.assertEqual(dock.tabs.currentIndex(), 0)
        finally:
            center = window.task_center
            window.close()
            center.shutdown()
            self.app.removeEventFilter(center)
            self.app.aboutToQuit.disconnect(center.shutdown)
            if getattr(self.app, '_amcl_task_center', None) is center:
                if previous_center is None:
                    del self.app._amcl_task_center
                else:
                    self.app._amcl_task_center = previous_center

    def test_embedded_recent_screenshots_cycle(self):
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        from PySide6.QtCore import QObject

        def as_list(value):
            return value.toVariant() if hasattr(value, "toVariant") else list(value or [])

        previous_center = getattr(self.app, '_amcl_task_center', None)
        window = MainWindow()
        window._save_window_geometry = lambda: None
        try:
            window.setGeometry(40, 40, 1100, 780)
            window.show()
            QTest.qWait(120)
            dock = window.ai_dock
            dock.setFloating(True)
            dock.setGeometry(700, 100, 300, 640)
            dock.show()
            # A non-vision model hides the button and the handler refuses to open.
            dock.settings.update({"ai_provider": "deepseek", "ai_model": "deepseek-chat",
                                  "ai_multimodal": False})
            dock.update_vision_ui()
            QTest.qWait(80)
            recent = dock.input.form.findChild(QObject, "recent")
            self.assertFalse(recent.property("visible"))
            dock._pick_recent_screenshots()
            QTest.qWait(40)
            self.assertEqual(dock.tabs.currentIndex(), 0)
            self.assertFalse(dock.screenshot_form.isVisible())

            dock.settings.update({"ai_provider": "openrouter", "ai_model": "vision-check",
                                  "ai_multimodal": True})
            dock.update_vision_ui()
            QTest.qWait(80)
            self.assertTrue(recent.property("visible"))
            dock.input.setText("保留最近截图前的草稿")

            with tempfile.TemporaryDirectory() as temporary:
                game = Path(temporary) / "game"
                shots = game / "screenshots"
                shots.mkdir(parents=True)
                first = shots / "first.png"
                second = shots / "second.png"
                for path, color in ((first, "red"), (second, "blue")):
                    image = QImage(64, 40, QImage.Format.Format_RGB32)
                    image.fill(QColor(color))
                    self.assertTrue(image.save(str(path)))
                os.utime(first, (1_700_000_100, 1_700_000_100))
                os.utime(second, (1_700_000_200, 1_700_000_200))
                form = dock.screenshot_form

                with patch("paths.GAME_DIR", str(game)):
                    recent.click()
                    QTest.qWait(80)
                    self.assertEqual(dock.tabs.currentIndex(), 5)
                    self.assertIsNone(QApplication.modalWindow())
                    self.assertTrue(form.isVisible())
                    self.assertEqual(
                        [row["name"] for row in as_list(form.property("shots"))],
                        ["second.png", "first.png"])

                    # Entering AI mode from the transient picker starts from chat.
                    window._finish_ai_focus_mode(True)
                    QTest.qWait(150)
                    self.assertTrue(window._ai_focus_mode)
                    self.assertEqual(dock.tabs.currentIndex(), 0)
                    window._finish_ai_focus_mode(False)
                    QTest.qWait(150)
                    self.assertFalse(window._ai_focus_mode)
                    self.assertEqual(dock.tabs.currentIndex(), 0)
                    self.assertEqual(dock.input.text(), "保留最近截图前的草稿")
                    self.assertEqual(dock.pending_images, [])

                    recent.click()
                    QTest.qWait(80)
                    form.toggle(0)
                    form.toggle(1)
                    add = form.findChild(QObject, "recentAdd")
                    self.assertTrue(add.property("enabled"))
                    add.click()
                    QTest.qWait(100)
                    self.assertEqual(dock.tabs.currentIndex(), 0)
                    self.assertEqual([item["path"] for item in dock.pending_images],
                                     [str(second), str(first)])
                    self.assertEqual(len(as_list(dock.input.form.property("images"))), 2)
                    self.assertEqual(dock.input.text(), "保留最近截图前的草稿")
                    self.assertTrue(first.exists() and second.exists())

                    # Returning to chat and toggling AI mode keeps draft and images.
                    window._finish_ai_focus_mode(True)
                    QTest.qWait(150)
                    window._finish_ai_focus_mode(False)
                    QTest.qWait(150)
                    self.assertEqual(dock.tabs.currentIndex(), 0)
                    self.assertEqual(dock.input.text(), "保留最近截图前的草稿")
                    self.assertEqual([item["path"] for item in dock.pending_images],
                                     [str(second), str(first)])

                    recent.click()
                    QTest.qWait(80)
                    form.toggle(0)
                    form.findChild(QObject, "recentCancel").click()
                    QTest.qWait(80)
                    self.assertEqual(dock.tabs.currentIndex(), 0)
                    self.assertEqual(len(dock.pending_images), 2)
                    self.assertEqual(as_list(form.property("selected")), [])
        finally:
            center = window.task_center
            window.close()
            center.shutdown()
            self.app.removeEventFilter(center)
            self.app.aboutToQuit.disconnect(center.shutdown)
            if getattr(self.app, '_amcl_task_center', None) is center:
                if previous_center is None:
                    del self.app._amcl_task_center
                else:
                    self.app._amcl_task_center = previous_center

    def test_one_header_handles_tabs_and_floating(self):
        from launcher_app.ai.chat_workspace import ChatWorkspace

        class Probe(QDockWidget):
            _on_floating_changed = AIChatDock._on_floating_changed
            _sync_resize_frame = AIChatDock._sync_resize_frame
            _is_wayland = staticmethod(lambda: False)

        main = QMainWindow()
        dock = Probe('AI 助手', main)
        view = ChatWorkspace()
        dock._container = view
        dock.setWidget(QWidget.createWindowContainer(view))
        tabs = view.rootObject()
        dock._dock_header = _DockHeader(dock, tabs, view)
        dock.topLevelChanged.connect(dock._on_floating_changed)
        main.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, dock)
        main.show()
        self.assertNotIsInstance(dock._dock_header, QWidget)
        self.assertIs(dock._dock_header.view, view)
        self.assertEqual(view.findChildren(SharedWallpaperSurface), [])
        self.assertEqual(dock._dock_header.height(), 58)
        self.assertEqual(tabs.property("pageTop"), 58)
        self.assertEqual(dock._dock_header.skills_button.property("text"), "技能与 MCP")
        dock._dock_header.archive_button.click()
        self.assertEqual(tabs.currentIndex(), 1)
        dock.setFloating(True)
        self.app.processEvents()
        self.assertTrue(dock.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground))
        self.assertFalse(view.testAttribute(Qt.WidgetAttribute.WA_AlwaysStackOnTop))
        value = dock.features()
        self.assertFalse(int(getattr(value, "value", value)) & 2)
        controls = dock._dock_header.controls
        controls.requested.emit("attach")
        self.assertTrue(dock.isFloating())

        class NoSystemMove:
            def startSystemMove(self):
                return False

        dock._dock_header._use_pointer_drag = lambda: False
        original_window_handle = dock.windowHandle
        dock.windowHandle = lambda: NoSystemMove()
        dock._dock_header._begin_drag()
        self.assertFalse(dock._dock_header._system_move_active)

        class SystemMove:
            called = False

            def startSystemMove(self):
                self.called = True
                return True

        system_move = SystemMove()
        dock.windowHandle = lambda: system_move
        dock._dock_header._begin_drag()
        self.assertTrue(system_move.called)
        self.assertTrue(dock._dock_header._system_move_active)
        dock._dock_header._finish_drag()
        self.assertFalse(dock._dock_header._system_move_active)
        # A second press after dropping the window must start a new move.
        system_move.called = False
        dock._dock_header._begin_drag()
        self.assertTrue(system_move.called)
        dock._dock_header._reset_drag()
        dock.windowHandle = original_window_handle

        dock._dock_header.rootObject().attachRequested.emit()
        self.app.processEvents()
        self.assertTrue(dock.isFloating())
        main.close()

    def test_outside_snap_follows_owner_without_docking(self):
        from launcher_app.ui.outside_snap import OutsideSnap
        main = QMainWindow()
        main.setGeometry(250, 80, 200, 200)
        dock = QDockWidget(main)
        main.addDockWidget(Qt.RightDockWidgetArea, dock)
        main.show()
        dock.setFloating(True)
        dock.resize(100, 100)
        snap = OutsideSnap(dock)
        for side in ("left", "right"):
            target = snap.target(side, main.frameGeometry().top() + 15)
            dock.move(target.topLeft())
            snap.attach()
            self.assertEqual(snap.side, side)
            main.move(main.pos().x()+10, main.pos().y()+5)
            snap.follow()
            self.app.processEvents()
            self.assertEqual(dock.frameGeometry(), snap.target(side, main.frameGeometry().top(), align=True))
            self.assertEqual(dock.frameGeometry().height(), main.frameGeometry().height())
            old_bottom = dock.frameGeometry().bottom()
            snap.match_height = False
            dock.setGeometry(dock.geometry().adjusted(0, 20, 0, 0))
            snap.resized_by_user()
            snap.follow()
            self.assertEqual(dock.frameGeometry().bottom(), old_bottom)
            top = dock.frameGeometry().top()
            dock.resize(dock.width(), dock.height()-10)
            snap.resized_by_user()
            snap.follow()
            self.assertEqual(dock.frameGeometry().top(), top)
            self.assertTrue(dock.isFloating())
        snap.side = None
        dock.move(main.frameGeometry().center())
        snap.attach()
        self.assertIsNone(snap.side)
        main.close()

    def test_floating_resize_frame_routes_edges_and_leaves_content_free(self):
        from types import SimpleNamespace
        from PySide6.QtQuickWidgets import QQuickWidget
        from launcher_app.ai.chat_workspace import ChatWorkspace
        from launcher_app.ui.floating_resize import FloatingResizeFrame

        main = QMainWindow()
        dock = QDockWidget(main)
        main.addDockWidget(Qt.RightDockWidgetArea, dock)
        view = ChatWorkspace()
        dock.setWidget(QWidget.createWindowContainer(view))
        main.show()
        frame = FloatingResizeFrame(dock, view)
        frame.sync()
        self.assertFalse(frame.root.property("active"))
        self.assertEqual(view.findChildren(QQuickWidget), [])
        dock.setFloating(True)
        dock.resize(400, 300)
        frame.sync()
        self.app.processEvents()
        self.assertTrue(frame.root.property("active"))
        self.assertEqual(frame.root.property("width"), 400)
        self.assertEqual(frame.root.property("height"), 300)
        requested = []
        snap = SimpleNamespace(match_height=True)
        dock._dock_header = SimpleNamespace(snap=snap)
        def resize(edges):
            requested.append(edges)
            return True
        dock.windowHandle = lambda: SimpleNamespace(startSystemResize=resize)
        for point, edge in [(QPoint(1, 1), Qt.TopEdge | Qt.LeftEdge),
                            (QPoint(1, 150), Qt.LeftEdge), (QPoint(200, 1), Qt.TopEdge),
                            (QPoint(200, 298), Qt.BottomEdge)]:
            snap.match_height = True
            QTest.mouseClick(view, Qt.LeftButton, pos=point)
            self.assertEqual(requested[-1], edge)
            self.assertEqual(snap.match_height, edge == Qt.LeftEdge)
        count = len(requested)
        QTest.mouseClick(view, Qt.LeftButton, pos=QPoint(200, 150))
        self.assertEqual(len(requested), count)
        dock.windowHandle = lambda: SimpleNamespace(startSystemResize=lambda _: False)
        snap.match_height = True
        QTest.mouseClick(view, Qt.LeftButton, pos=QPoint(200, 1))
        self.assertTrue(snap.match_height)
        dock.setFloating(False)
        frame.sync()
        self.assertFalse(frame.root.property("active"))
        main.close()

    def test_action_confirmation_is_a_nonmodal_card_and_stop_unblocks_worker(self):
        class Probe(QDockWidget):
            _on_action_confirm_ui = AIChatDock._on_action_confirm_ui
            _stop_agent_run = AIChatDock._stop_agent_run

            def _append_system(self, message):
                self.last_message = message

        dock = Probe()
        container = SharedWallpaperSurface("ChatBackdrop.qml", {})
        dock._container = container
        dock.setWidget(QWidget.createWindowContainer(container))
        dock.settings = {'ai_response_style': 'plain'}
        dock._agent_cancel = threading.Event()
        dock.show()
        result, finished = [], threading.Event()
        dock._on_action_confirm_ui('list_instances', '查看实例', result, finished)
        self.assertFalse(finished.is_set())
        self.assertIsNotNone(dock._confirm_card)
        self.assertGreater(container.rootObject().property("confirmationHeight"), 0)
        self.assertEqual(dock.windowModality(), Qt.WindowModality.NonModal)
        from PySide6.QtCore import QObject
        dock._confirm_card.findChild(QObject, "stop").click()
        self.assertTrue(finished.is_set())
        self.assertTrue(dock._agent_cancel.is_set())
        self.assertEqual(result, [(False, False)])
        self.assertEqual(container.rootObject().property("confirmationHeight"), 0)
        dock.close()


def test_scene_resize_uses_floating_qquickview_as_window():
    from types import SimpleNamespace
    from launcher_app.ai.assistant import AIChatScene

    class Probe:
        _scene_resize_requested = AIChatScene._scene_resize_requested

        def __init__(self, view):
            self._floating_window = view

        def isFloating(self):
            return True

    requested = []
    view = SimpleNamespace(startSystemResize=lambda edges: requested.append(edges) or True)
    Probe(view)._scene_resize_requested(Qt.TopEdge | Qt.LeftEdge)
    assert requested == [Qt.TopEdge | Qt.LeftEdge]


if __name__ == '__main__':
    unittest.main()
