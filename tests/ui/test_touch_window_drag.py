from PySide6.QtCore import QPoint
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from main import MainWindow


def test_touching_titlebar_drags_main_window(qtbot):
    app = QApplication.instance() or QApplication([])
    previous_center = getattr(app, '_amcl_task_center', None)
    window = MainWindow()
    window._save_window_geometry = lambda: None
    try:
        window.setGeometry(240, 180, 980, 660)
        window.show()
        for _ in range(10):
            app.processEvents()
        before = window.geometry()
        device = QTest.createTouchDevice()
        # Stay below the 30x22 top-left resize corner on Linux while still
        # pressing inside the 40px title bar.
        QTest.touchEvent(window, device).press(0, QPoint(5, 30)).commit()
        for _ in range(10):
            app.processEvents()
        QTest.touchEvent(window, device).move(0, QPoint(65, 80)).commit()
        for _ in range(10):
            app.processEvents()
        QTest.touchEvent(window, device).release(0, QPoint(65, 80)).commit()
        for _ in range(10):
            app.processEvents()
        assert window.geometry().topLeft() == before.topLeft() + QPoint(60, 50)
        assert window.size() == before.size()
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
