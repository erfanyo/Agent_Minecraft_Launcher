from types import SimpleNamespace

from PySide6.QtCore import QPoint, QPointF, QRect, Qt

from launcher_app.ai.assistant import AIChatScene


def test_safe_floating_geometry_clamps_native_coordinates_at_200_percent():
    screen = SimpleNamespace(devicePixelRatio=lambda: 2.0)
    host = SimpleNamespace(main=SimpleNamespace(screen=lambda: screen))
    result = AIChatScene._safe_floating_geometry(
        host, QRect(17021, 16640, 360, 640))
    assert result == QRect(16023, 15743, 360, 640)
    assert (result.x() + result.width()) * 2 <= 32767
    assert (result.y() + result.height()) * 2 <= 32767


def test_safe_floating_geometry_keeps_normal_coordinates_untouched():
    screen = SimpleNamespace(devicePixelRatio=lambda: 1.0)
    host = SimpleNamespace(main=SimpleNamespace(screen=lambda: screen))
    original = QRect(120, 80, 360, 640)
    assert AIChatScene._safe_floating_geometry(host, original) == original


def test_drag_movement_cannot_bypass_floating_geometry_clamp():
    class Window:
        def __init__(self):
            self.rect = QRect(1057, 228, 360, 640)

        def geometry(self):
            return QRect(self.rect)

        def setGeometry(self, rect):
            self.rect = QRect(rect)

    screen = SimpleNamespace(devicePixelRatio=lambda: 2.0)
    window = Window()

    class Host:
        def __init__(self):
            self.main = SimpleNamespace(screen=lambda: screen)
            self._floating_window = window
            self._floating_drag_offset = QPoint(201, -1)

        def isFloating(self):
            return True

        def _scene_point(self, value):
            return AIChatScene._scene_point(value)

        def _scene_drag_point(self, value):
            return AIChatScene._scene_point(value)

        def _safe_floating_geometry(self, rect):
            return AIChatScene._safe_floating_geometry(self, rect)

    AIChatScene._scene_drag_moved(Host(), QPointF(34042, 33280))
    assert window.rect == QRect(16023, 15743, 360, 640)


def test_mouse_drag_point_uses_cursor_position_not_qml_drift(monkeypatch):
    class FakeApp:
        @staticmethod
        def platformName():
            return 'windows'

        @staticmethod
        def screens():
            return [SimpleNamespace(geometry=lambda: QRect(0, 0, 1704, 1136))]

    monkeypatch.setattr('launcher_app.ai.assistant.QGuiApplication', FakeApp)
    monkeypatch.setattr('launcher_app.ai.assistant.QCursor',
                        SimpleNamespace(pos=lambda: QPoint(1010, 506)))

    class Host:
        _floating_drag_origin = QPoint(1258, 227)
        _floating_drag_touch = False

        def _scene_point(self, value):
            return AIChatScene._scene_point(value)

        def _drag_cursor_available(self):
            return AIChatScene._drag_cursor_available()

    got = AIChatScene._scene_drag_point(Host(), QPointF(9999, 9999))
    assert got == QPoint(1010, 506)


def test_mouse_drag_origin_equals_cursor_at_press(monkeypatch):
    class FakeApp:
        @staticmethod
        def platformName():
            return 'windows'

        @staticmethod
        def screens():
            return [SimpleNamespace(geometry=lambda: QRect(0, 0, 1704, 1136))]

    monkeypatch.setattr('launcher_app.ai.assistant.QGuiApplication', FakeApp)
    monkeypatch.setattr('launcher_app.ai.assistant.QCursor',
                        SimpleNamespace(pos=lambda: QPoint(1288, 314)))

    class Host:
        _scene_nav = None
        _floating_drag_origin = None
        _floating_drag_offset = None
        _floating_drag_cursor = None
        _floating_drag_touch = False

        def _drag_cursor_available(self):
            return True

        def _scene_point(self, value):
            return AIChatScene._scene_point(value)

        def isFloating(self):
            return False

    host = Host()
    AIChatScene._scene_drag_started(host, QPointF(1258, 227))
    assert host._floating_drag_origin == QPoint(1288, 314)
    assert host._floating_drag_touch is False


def test_mouse_drag_keeps_the_grabbed_handle_under_the_cursor(monkeypatch):
    class FakeApp:
        @staticmethod
        def platformName():
            return 'windows'

        @staticmethod
        def screens():
            return [SimpleNamespace(geometry=lambda: QRect(0, 0, 1704, 1136))]

    cursor = [QPoint(1080, 225)]
    monkeypatch.setattr('launcher_app.ai.assistant.QGuiApplication', FakeApp)
    monkeypatch.setattr('launcher_app.ai.assistant.QCursor',
                        SimpleNamespace(pos=lambda: cursor[0]))

    class Window:
        def __init__(self):
            self.rect = QRect(1040, 200, 360, 600)

        def position(self):
            return self.rect.topLeft()

        def geometry(self):
            return QRect(self.rect)

        def setGeometry(self, rect):
            self.rect = QRect(rect)

    class Host:
        _scene_nav = None
        _floating = True
        _floating_window = Window()
        _floating_drag_origin = None
        _floating_drag_offset = None
        _floating_drag_cursor = None
        _floating_drag_touch = False

        def _drag_cursor_available(self):
            return True

        def _scene_point(self, value):
            return AIChatScene._scene_point(value)

        def _scene_drag_point(self, value):
            return AIChatScene._scene_drag_point(self, value)

        def _safe_floating_geometry(self, rect):
            return QRect(rect)

        def isFloating(self):
            return True

    host = Host()
    AIChatScene._scene_drag_started(host, QPointF(1070, 230))
    assert host._floating_drag_origin == QPoint(1080, 225)
    assert host._floating_drag_offset == QPoint(40, 25)
    cursor[0] = QPoint(1117, 254)
    AIChatScene._scene_drag_moved(host, QPointF(1, 1))
    assert host._floating_window.rect.topLeft() == QPoint(1077, 229)
    assert host._floating_drag_offset == QPoint(40, 25)


def test_snap_uses_remaining_side_width_and_matches_owner_height():
    screen = SimpleNamespace(availableGeometry=lambda: QRect(0, 0, 1704, 1088),
                             devicePixelRatio=lambda: 2.0)
    owner = QRect(321, 172, 1120, 720)

    class Window:
        def __init__(self, rect):
            self.rect = rect

        def x(self):
            return self.rect.x()

        def width(self):
            return self.rect.width()

        def height(self):
            return self.rect.height()

        def setGeometry(self, rect):
            self.rect = QRect(rect)

        def raise_(self):
            pass

    class Host:
        def __init__(self, window):
            self.main = SimpleNamespace(geometry=lambda: owner, screen=lambda: screen)
            self._floating_window = window

        def _is_wayland(self):
            return False

        def _safe_floating_geometry(self, rect):
            return AIChatScene._safe_floating_geometry(self, rect)

    right = Window(QRect(1441, 100, 360, 640))
    AIChatScene._snap_floating_window(Host(right))
    assert right.rect == QRect(1441, 172, 263, 720)

    left = Window(QRect(-39, 100, 360, 640))
    AIChatScene._snap_floating_window(Host(left))
    assert left.rect == QRect(0, 172, 321, 720)


def test_window_pin_accepts_qquickview_handle():
    from PySide6.QtWidgets import QApplication
    from PySide6.QtQuick import QQuickView
    from launcher_app.ui.anchored_window import set_window_pinned

    app = QApplication.instance() or QApplication([])
    view = QQuickView()
    view.show()
    app.processEvents()
    assert set_window_pinned(view, True, keep_window_visible=True) is True
    assert bool(view.flags() & Qt.WindowType.WindowStaysOnTopHint)
    assert set_window_pinned(view, False, keep_window_visible=True) is True
    assert not bool(view.flags() & Qt.WindowType.WindowStaysOnTopHint)
    view.close()


def test_touch_drag_falls_back_to_qml_point_when_cursor_does_not_move(monkeypatch):
    class FakeApp:
        @staticmethod
        def platformName():
            return 'windows'

        @staticmethod
        def screens():
            return [SimpleNamespace(geometry=lambda: QRect(0, 0, 1704, 1136))]

    monkeypatch.setattr('launcher_app.ai.assistant.QGuiApplication', FakeApp)
    monkeypatch.setattr('launcher_app.ai.assistant.QCursor',
                        SimpleNamespace(pos=lambda: QPoint(1000, 500)))

    class Host:
        _floating_drag_origin = QPoint(1258, 227)
        _floating_drag_touch = True

        def _scene_point(self, value):
            return AIChatScene._scene_point(value)

        def _drag_cursor_available(self):
            return AIChatScene._drag_cursor_available()

    got = AIChatScene._scene_drag_point(Host(), QPointF(1300, 260))
    assert got == QPoint(1300, 260)
