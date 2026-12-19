import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QPlainTextEdit, QWidget

from launcher_app.ui.download_indicator import (DownloadIndicator, _paint_color,
                                                bind_download_detail, download_detail_labels)
from launcher_app.ui.task_tabs import TaskTabs
from launcher_app.ui.ui_tokens import set_theme_mode, set_wallpaper_active, current_token


def test_status_ball_states_and_drag():
    app = QApplication.instance() or QApplication([])
    parent = QWidget()
    parent.resize(300, 200)
    parent.show()
    ball = DownloadIndicator(parent)
    ball.move(230, 130)
    ball.show()
    assert ball._waiting
    ball.set_progress(1, 10)
    assert not ball._waiting and not ball._completed
    view = ball.rootObject()
    assert view.property("progress") == 0.1
    assert view.property("symbol") == "↓"
    ball.set_completed()
    assert ball._completed
    assert view.property("symbol") == "✓"
    ball.set_failed()
    assert ball._failed and not ball._completed
    ball.set_waiting()
    assert ball._waiting and not ball._failed
    ball.set_task_summary(2, 0)
    assert view.property("spinning") and view.property("symbol") == "2"
    ball.set_task_summary(2, 1)
    assert not view.property("spinning") and view.property("symbol") == "?"
    ball.set_persistent_failure(True)
    assert view.property("symbol") == "×"
    ball.set_persistent_failure(False)
    assert view.property("symbol") == "?"

    QTest.mousePress(ball, Qt.MouseButton.LeftButton, pos=ball.rect().center())
    QTest.mouseMove(ball, ball.rect().center() + ball.rect().topLeft() + ball.rect().center())
    QTest.mouseRelease(ball, Qt.MouseButton.LeftButton, pos=ball.rect().center())
    assert ball.parentWidget() is parent
    app.processEvents()


def test_status_details_has_separate_logs():
    app = QApplication.instance() or QApplication([])
    details = TaskTabs(closable=False)
    page = details.create_download(download_detail_labels())
    bind_download_detail(page, ["下载测试"], 0, 1)
    details.addTab(page, "下载任务")
    launcher_log = QPlainTextEdit()
    details.addTab(launcher_log, "启动器日志")
    assert details.count() == 2
    assert details.tabText(0) == "下载任务"
    assert details.tabText(1) == "启动器日志"
    assert details.widget(1) is launcher_log
    assert not details.form.property("closable")
    details.form.selectTab.emit(1)
    assert details.current is launcher_log and not launcher_log.isHidden()
    details.form.selectTab.emit(0)
    assert details.current is details.widget(0) and launcher_log.isHidden()
    details.close()
    app.processEvents()


def test_wallpaper_button_color_is_not_black_in_light_mode():
    app = QApplication.instance() or QApplication([])
    set_theme_mode("light")
    set_wallpaper_active(True)
    try:
        color = _paint_color(current_token("btn_bg"))
        assert color.isValid()
        assert color.red() > 220 and color.green() > 220 and color.blue() > 220
    finally:
        set_wallpaper_active(False)
        set_theme_mode("system")
    app.processEvents()


def test_download_indicator_scene_summary_updates_ball_counts():
    from PySide6.QtCore import QObject, Signal
    from launcher_app.ui.download_indicator import DownloadIndicatorScene

    class Ball(QObject):
        clicked = Signal()
        dragFinished = Signal(float, float)

    class Shell(QObject):
        def __init__(self, ball):
            super().__init__()
            self._ball = ball

        def rootObject(self):
            return self

        def findChild(self, _type, _name):
            return self._ball

    app = QApplication.instance() or QApplication([])
    ball = Ball()
    scene = DownloadIndicatorScene(Shell(ball))
    scene.set_task_summary(1, 0)
    assert ball.property("activeTasks") == 1
    scene.set_task_summary(0, 0)
    assert ball.property("activeTasks") == 0
    app.processEvents()
