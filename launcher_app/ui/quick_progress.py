"""Qt Quick progress for a background operation. Closing its view leaves work running."""
from PySide6.QtCore import QTimer

from launcher_app.ui.workspace.quick_dialog import QuickDialog


class ProgressWindow(QuickDialog):
    def __init__(self, parent, title, message):
        super().__init__(parent, "TaskProgress.qml", title, (440, 136), {
            "status": message, "compact": True, "cancelLabel": ""})
        parent.destroyed.connect(self.deleteLater)

    def attach(self, task):
        task.status.connect(self.set_status)
        task.progress.connect(self.set_progress)
        task.finished.connect(self.deleteLater)
        # Fast preflight failures can finish before a first paint; showing the
        # empty progress dialog for those makes a blank window flash past.
        # Delay the reveal slightly and only show it if work is still running.
        timer = QTimer(self)
        timer.setSingleShot(True)
        timer.timeout.connect(lambda: self.show() if task.is_running else None)
        timer.start(220)

    def set_status(self, message):
        self.content.setProperty("status", str(message))

    def set_progress(self, done, total):
        self.content.setProperty("busy", total <= 0)
        self.content.setProperty("progress", min(1000, max(0, done * 1000 // total)) if total > 0 else 0)
