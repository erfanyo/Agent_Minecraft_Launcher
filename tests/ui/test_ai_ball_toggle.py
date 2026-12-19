import time

from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from launcher_app.ui.ui_anim import is_animations_enabled, set_animations_enabled
from main import MainWindow


def test_status_ball_opens_animates_and_second_click_retracts(qtbot):
    app = QApplication.instance() or QApplication([])
    previous_motion = is_animations_enabled()
    previous_center = getattr(app, '_amcl_task_center', None)
    window = MainWindow()
    window._save_window_geometry = lambda: None
    try:
        window.setGeometry(40, 40, 1020, 680)
        window.show()
        QTest.qWait(100)
        set_animations_enabled(True)
        window._open_status_ball()
        dock = window.ai_dock
        root = dock.rootObject()
        assert dock.isVisible() and dock.isFloating()
        assert dock._window_animation is not None
        assert float(root.property('opacity')) < 0.5
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline and float(root.property('opacity')) < 0.99:
            QTest.qWait(40)
        assert float(root.property('opacity')) > 0.99
        assert float(root.property('scale')) > 0.99

        window._open_status_ball()
        assert not dock.isVisible()
        assert dock._window_animation is not None
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline and dock._floating_window.isVisible():
            QTest.qWait(40)
        assert not dock._floating_window.isVisible()

        window._open_status_ball()
        assert dock.isVisible() and dock.isFloating()
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline and float(root.property('opacity')) < 0.99:
            QTest.qWait(40)
        assert float(root.property('opacity')) > 0.99
    finally:
        center = window.task_center
        window.close()
        center.shutdown()
        app.removeEventFilter(center)
        app.aboutToQuit.disconnect(center.shutdown)
        if getattr(app, '_amcl_task_center', None) is center:
            if previous_center is None:
                del app._amcl_task_center
            else:
                app._amcl_task_center = previous_center
        set_animations_enabled(previous_motion)
