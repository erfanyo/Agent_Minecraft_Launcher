from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QWidget

from launcher_app.ui.quick_progress import ProgressWindow


class _Task(QObject):
    status = Signal(str)
    progress = Signal(int, int)
    finished = Signal()

    def __init__(self):
        super().__init__()
        self.is_running = True


def test_progress_window_does_not_flash_for_fast_tasks(qtbot):
    parent = QWidget()
    qtbot.addWidget(parent)
    shown = []

    class Tracked(ProgressWindow):
        def show(self):
            shown.append(True)
            super().show()

    fast = Tracked(parent, 'title', 'message')
    task = _Task()
    fast.attach(task)
    assert shown == []
    task.is_running = False
    task.finished.emit()
    qtbot.wait(260)
    assert shown == []

    slow = Tracked(parent, 'title', 'message')
    slow_task = _Task()
    slow.attach(slow_task)
    qtbot.wait(260)
    assert shown == [True]
    slow_task.is_running = False
    slow_task.finished.emit()
