from PySide6.QtCore import QRect
from PySide6.QtGui import QColor, QPixmap
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from main import MainWindow


def test_floating_wallpaper_slice_follows_and_clamps_each_axis(qtbot):
    app = QApplication.instance() or QApplication([])
    previous_center = getattr(app, '_amcl_task_center', None)
    window = MainWindow()
    window._save_window_geometry = lambda: None
    try:
        window.setGeometry(300, 200, 1020, 680)
        window.show()
        QTest.qWait(80)
        window.open_chat_window()
        QTest.qWait(80)
        dock = window.ai_dock
        view = dock._floating_window
        layer = dock._floating_wallpaper
        pixmap = QPixmap(4000, 2000)
        pixmap.fill(QColor('red'))
        window._wallpaper_scaled = pixmap
        window._wallpaper_ox = 100
        window._wallpaper_oy = 30
        window._wallpaper_mask = 0.2

        view.setGeometry(QRect(300, 220, 360, 600))
        QTest.qWait(30)
        assert layer.sample.topLeft().toTuple() == (100, 50)
        view.setGeometry(QRect(1220, 220, 360, 600))  # beyond the right edge
        QTest.qWait(30)
        assert layer.sample.topLeft().toTuple() == (100 + 1020 - 360, 50)
        view.setGeometry(QRect(100, 220, 360, 600))  # beyond the left edge
        QTest.qWait(30)
        assert layer.sample.topLeft().toTuple() == (100, 50)
        view.setGeometry(QRect(500, 900, 360, 600))  # below the main window
        QTest.qWait(30)
        assert layer.sample.topLeft().toTuple() == (100 + 200, 30 + 80)
        window.setPosition(window.x() - 50, window.y())
        QTest.qWait(30)
        assert layer.sample.topLeft().toTuple() == (100 + 250, 30 + 80)
        assert layer.isVisible()
    finally:
        if window._ai_focus_mode:
            window._finish_ai_focus_mode(False)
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


def test_focus_mode_chat_gets_the_right_shared_wallpaper_slice(qtbot):
    app = QApplication.instance() or QApplication([])
    previous_center = getattr(app, '_amcl_task_center', None)
    window = MainWindow()
    window._save_window_geometry = lambda: None
    try:
        window.setGeometry(300, 200, 1020, 680)
        window.show()
        QTest.qWait(80)
        window.open_chat_window()
        QTest.qWait(80)
        window._toggle_ai_focus_mode()
        QTest.qWait(200)
        dock = window.ai_dock
        root = dock.rootObject()
        pixmap = QPixmap(4000, 2000)
        pixmap.fill(QColor('red'))
        window._wallpaper_scaled = pixmap
        window._wallpaper_ox = 100
        window._wallpaper_oy = 30
        window._wallpaper_mask = 0.2
        dock._sync_wallpaper_view()
        layer = dock._floating_wallpaper
        assert layer.parentItem() is root.parentItem()
        assert layer.isVisible()
        assert (round(layer.sample.x()), round(layer.sample.y())) == (100 + 306, 30 + 40)
    finally:
        if window._ai_focus_mode:
            window._finish_ai_focus_mode(False)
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
