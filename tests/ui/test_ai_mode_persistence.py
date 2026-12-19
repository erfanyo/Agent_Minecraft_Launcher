from PySide6.QtTest import QTest
from PySide6.QtGui import QColor, QPixmap
from PySide6.QtWidgets import QApplication

from main import MainWindow
from settings import load_settings, update_settings


def _remember(enabled):
    update_settings(lambda live: live.__setitem__('ai_focus_mode', enabled))


def test_ai_mode_is_remembered_across_window_reopen(qtbot):
    from launcher_app.ui.ui_anim import set_animations_enabled

    app = QApplication.instance() or QApplication([])
    previous_center = getattr(app, '_amcl_task_center', None)
    previous_mode = bool(load_settings().get('ai_focus_mode', False))
    _remember(False)
    set_animations_enabled(False)
    windows = []

    def dispose(window):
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

    try:
        first = MainWindow()
        windows.append(first)
        first._save_window_geometry = lambda: None
        first.setGeometry(40, 40, 1020, 680)
        first.show()
        QTest.qWait(80)
        first._finish_ai_focus_mode(True)
        QTest.qWait(120)
        assert first._ai_focus_mode
        assert load_settings().get('ai_focus_mode') is True
        dispose(first)
        windows.remove(first)

        second = MainWindow()
        windows.append(second)
        second._save_window_geometry = lambda: None
        second.setGeometry(40, 40, 1020, 680)
        second.show()
        QTest.qWait(200)
        for _ in range(20):
            if second.ai_focus_sidebar.width() == second._ai_focus_rail_width():
                break
            QTest.qWait(50)
        assert second._ai_focus_mode
        assert second.main_tabs.currentWidget() is second.ai_focus_sidebar
        assert second.ai_focus_sidebar.width() == second._ai_focus_rail_width()
        pixmap = QPixmap(4000, 2000)
        pixmap.fill(QColor('red'))
        second._wallpaper_scaled = pixmap
        second._wallpaper_ox = 100
        second._wallpaper_oy = 30
        second._wallpaper_mask = 0.2
        second.ai_dock._sync_wallpaper_view()
        layer = second.ai_dock._floating_wallpaper
        assert layer is not None and layer.isVisible()
        assert (round(layer.sample.x()), round(layer.sample.y())) == (100 + 306, 30 + 40)
        second._finish_ai_focus_mode(False)
        QTest.qWait(80)
        assert load_settings().get('ai_focus_mode') is False
    finally:
        for window in list(windows):
            dispose(window)
            windows.remove(window)
        _remember(previous_mode)
