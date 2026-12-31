import pytest
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from launcher_app.ui.ui_anim import is_animations_enabled, set_animations_enabled
from main import MainWindow


pytestmark = pytest.mark.ui


def test_skin_editor_enter_and_leave_use_circular_reveal(qtbot, capfd):
    app = QApplication.instance() or QApplication([])
    previous_motion = is_animations_enabled()
    previous_center = getattr(app, "_amcl_task_center", None)
    window = MainWindow()
    window._save_window_geometry = lambda: None
    try:
        window.setGeometry(40, 40, 1020, 680)
        window.show()
        QTest.qWait(120)
        set_animations_enabled(True)
        home = window.home_panel
        window.main_tabs.setCurrentWidget(home)
        QTest.qWait(80)

        home.login_card.open_skin_studio()
        shell = window.rootObject()
        page = window.skin_page
        assert window.main_tabs.currentWidget() is page
        assert shell.property("skinRevealActive") is True
        assert shell.property("skinRevealOpening") is True
        assert shell.property("skinRevealImage").startswith("file:")
        # Radius stays at its 0.0 start value until the screenshot finishes decoding;
        # wait for actual animation progress instead of assuming decode < 120ms.
        qtbot.waitUntil(lambda: shell.property("skinRevealRadius") > 0
                        and shell.property("skinRevealActive") is True, timeout=1000)
        assert 0 < shell.property("skinRevealRadius")
        # Reveal waits for screenshot decode (up to 150ms) before its 360ms
        # animation; under full-suite load fixed sleeps race with completion.
        qtbot.waitUntil(lambda: shell.property("skinRevealActive") is False, timeout=1500)
        assert shell.property("skinRevealImage") == ""

        page.leave()
        qtbot.waitUntil(lambda: window.main_tabs.currentWidget() is home
                        and shell.property("skinRevealActive") is True, timeout=1000)
        assert shell.property("skinRevealRadius") > 0
        assert shell.property("skinRevealOpening") is False
        qtbot.waitUntil(lambda: shell.property("skinRevealActive") is False, timeout=1500)
        assert window.main_tabs.currentWidget() is home
        assert shell.property("skinRevealRadius") == 0
        _stdout, stderr = capfd.readouterr()
        assert "TypeError" not in stderr
    finally:
        center = window.task_center
        window.close()
        center.shutdown()
        app.removeEventFilter(center)
        app.aboutToQuit.disconnect(center.shutdown)
        if getattr(app, "_amcl_task_center", None) is center:
            if previous_center is None:
                del app._amcl_task_center
            else:
                app._amcl_task_center = previous_center
        set_animations_enabled(previous_motion)
