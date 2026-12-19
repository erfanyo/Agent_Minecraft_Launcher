"""Transient, non-interactive status notices anchored to the draggable launcher ball."""
from PySide6.QtCore import QEvent, QObject, Qt, QTimer
from math import ceil


from launcher_app.ui.ui_style import danger_color, success_color


class StatusBubbleScene(QObject):
    """Transient status notice backed by the shared shell overlay."""

    def __init__(self, ball, shell):
        super().__init__(shell)
        self.ball = ball
        self.shell = shell
        self.bubble = shell.rootObject().findChild(QObject, "statusBubble")
        if self.bubble is None:
            raise RuntimeError("WorkspaceShell.qml is missing statusBubble")
        self.host = ball.parentWidget()
        self.error = False
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self._expire)
        if self.host is not None:
            self.host.installEventFilter(self)
        self.bubble.setProperty("visible", False)

    def report_status(self, message):
        if self.error and self.timer.isActive():
            return
        self.report(message, message.startswith(("失败", "错误", "异常", "下载失败", "❌")))

    def report(self, message, error):
        if not message or not self.ball.isVisible():
            return
        if self.host is not None and self.host.window().isMinimized():
            return
        if self.error and self.timer.isActive() and not error:
            return
        self.error = error
        color = danger_color() if error else success_color()
        self.bubble.setProperty("outline", color)
        self.bubble.setProperty("marker", "!" if error else "✓")
        self.bubble.setProperty("message", " ".join(message.split()))
        self._place()
        self.bubble.setProperty("visible", True)
        self.timer.start(5000 if error else 2000)

    def _place(self):
        host = self.host
        if host is None:
            return
        width = min(max(1, host.width() - 8), 340,
                    ceil(self.bubble.property("naturalWidth")))
        self.bubble.setProperty("width", width)
        self.bubble.setProperty("height", ceil(self.bubble.property("naturalHeight")))
        rect = self.ball.geometry()
        x = rect.left() - width - 6
        if x < 4:
            x = rect.right() + 7
        x = max(0, min(x, host.width() - width))
        y = rect.center().y() - int(self.bubble.property("height")) // 2
        if x < rect.right() and x + width > rect.left():
            y = (rect.top() - int(self.bubble.property("height")) - 4
                 if rect.top() > int(self.bubble.property("height")) else rect.bottom() + 4)
        y = max(0, min(y, host.height() - int(self.bubble.property("height"))))
        self.bubble.setProperty("x", x)
        self.bubble.setProperty("y", y)

    def eventFilter(self, obj, event):
        from shiboken6 import isValid
        if not isValid(self.bubble):
            return False
        if (self.bubble.property("visible")
                and event.type() in (QEvent.Type.Move, QEvent.Type.Resize)):
            self._place()
        if event.type() == QEvent.Type.Hide:
            self.timer.stop()
            self.error = False
            self.bubble.setProperty("visible", False)
        return super().eventFilter(obj, event)

    def _expire(self):
        self.bubble.setProperty("visible", False)
        self.error = False


def __getattr__(name):
    if name != 'StatusBubble':
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    from launcher_app.ui.workspace.quick_surface import QuickSurface

    class StatusBubble(QuickSurface):
        def __init__(self, ball):
            super().__init__('StatusBubble.qml', {}, ball.parentWidget())
            self.ball = ball
            self.error = False
            self.timer = QTimer(self)
            self.timer.setSingleShot(True)
            self.timer.timeout.connect(self._expire)
            self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            self.hide()
            ball.installEventFilter(self)
            self.parentWidget().installEventFilter(self)

        def report_status(self, message):
            if self.error and self.timer.isActive():
                return
            self.report(message, message.startswith(("失败", "错误", "异常", "下载失败", "❌")))

        def report(self, message, error):
            if not message or not self.ball.isVisible() or self.window().isMinimized():
                return
            if self.error and self.timer.isActive() and not error:
                return
            self.error = error
            color = danger_color() if error else success_color()
            root = self.rootObject()
            root.setProperty("outline", color)
            root.setProperty("marker", "!" if error else "✓")
            root.setProperty("message", " ".join(message.split()))
            self.setAccessibleName(message)
            self._place()
            self.show()
            self.raise_()
            self.timer.start(5000 if error else 2000)

        def _place(self):
            host = self.parentWidget()
            root = self.rootObject()
            width = min(max(1, host.width() - 8), 340, ceil(root.property("naturalWidth")))
            self.setFixedWidth(width)
            root.setWidth(width)
            self.setFixedHeight(ceil(root.property("naturalHeight")))
            rect = self.ball.geometry()
            x = rect.left() - self.width() - 6
            if x < 4:
                x = rect.right() + 7
            x = max(0, min(x, host.width() - self.width()))
            y = rect.center().y() - self.height() // 2
            if x < rect.right() and x + self.width() > rect.left():
                y = rect.top() - self.height() - 4 if rect.top() > self.height() else rect.bottom() + 4
            self.move(x, max(0, min(y, host.height() - self.height())))

        def eventFilter(self, obj, event):
            if self.isVisible() and event.type() in (QEvent.Type.Move, QEvent.Type.Resize):
                self._place()
            if event.type() == QEvent.Type.Hide:
                self.timer.stop()
                self.error = False
                self.hide()
            return super().eventFilter(obj, event)

        def _expire(self):
            self.hide()
            self.error = False
    globals()['StatusBubble'] = StatusBubble
    return StatusBubble
