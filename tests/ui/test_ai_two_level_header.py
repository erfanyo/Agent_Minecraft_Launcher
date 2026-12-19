from PySide6.QtCore import QObject, QPointF
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from main import MainWindow


def test_ai_header_switches_between_ai_subtabs_and_task_tabs(qtbot):
    app = QApplication.instance() or QApplication([])
    previous_center = getattr(app, '_amcl_task_center', None)
    window = MainWindow()
    window._save_window_geometry = lambda: None
    try:
        window.setGeometry(40, 40, 1100, 780)
        window.show()
        QTest.qWait(100)
        dock = window.ai_dock
        dock.show()
        QTest.qWait(30)
        root = dock.rootObject()
        nav = root.findChild(QObject, 'windowTabs')
        assert nav.findChild(QObject, 'aiTab').property('visible')
        assert nav.findChild(QObject, 'tasks').property('visible')
        assert nav.findChild(QObject, 'chat').property('visible')
        assert root.property('headerHeight') == 58
        assert nav.findChild(QObject, 'aiTab').property('selected')

        dock.tabs.setCurrentIndex(2)
        QTest.qWait(30)
        assert root.property('headerHeight') == 30
        assert root.property('showTasks')
        backing = root.findChild(QObject, 'taskWorkspaceBacking')
        assert backing is not None and backing.property('visible')
        assert 0 < backing.property('color').alpha() < 255
        assert nav.findChild(QObject, 'tasks').property('selected')
        for key in ('chat', 'windowArchive', 'skills'):
            assert not nav.findChild(QObject, key).property('visible')

        dock.tabs.setCurrentIndex(0)
        QTest.qWait(30)
        assert root.property('headerHeight') == 58
        assert not root.property('showTasks')
        for key in ('chat', 'windowArchive', 'skills'):
            assert nav.findChild(QObject, key).property('visible')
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


def test_ai_mode_button_sits_after_tasks_and_toggles_focus_mode(qtbot):
    app = QApplication.instance() or QApplication([])
    previous_center = getattr(app, '_amcl_task_center', None)
    window = MainWindow()
    window._save_window_geometry = lambda: None
    try:
        window.setGeometry(40, 40, 1020, 680)
        window.show()
        QTest.qWait(80)
        window.open_chat_window()
        QTest.qWait(80)
        dock = window.ai_dock
        nav = dock.rootObject().findChild(QObject, 'windowTabs')
        mode = nav.findChild(QObject, 'mode')
        tasks = nav.findChild(QObject, 'tasks')
        focus_return = nav.findChild(QObject, 'focusReturn')
        window_actions = nav.findChild(QObject, 'windowActions')
        assert mode.property('visible') and mode.property('text') == 'AI 模式'
        assert mode.property('x') > tasks.property('x')
        assert not focus_return.property('visible') and window_actions.property('visible')
        mode.click()
        QTest.qWait(200)
        assert window._ai_focus_mode
        assert focus_return.property('visible') and focus_return.property('text') == '常规模式'
        assert not window_actions.property('visible') and not mode.property('visible')
        assert window.ai_focus_sidebar.width() == window._ai_focus_rail_width()
        assert not nav.property('dockDragEnabled')
        dock._scene_drag_started(QPointF(10, 10))
        assert dock._floating_drag_origin is None
        focus_return.click()
        QTest.qWait(120)
        assert not window._ai_focus_mode and mode.property('text') == 'AI 模式'
        assert mode.property('visible') and window_actions.property('visible')
        assert not focus_return.property('visible')
        assert nav.property('dockDragEnabled')
        assert dock.isFloating()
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
