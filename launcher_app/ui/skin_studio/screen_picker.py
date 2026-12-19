from PySide6.QtCore import QObject, QEvent, Qt, Signal
from PySide6.QtGui import QColor, QGuiApplication
from launcher_app.core.i18n import t


class ScreenPicker(QObject):
    picked = Signal(QColor)
    notice = Signal(str)

    def __init__(self, host, root=None):
        super().__init__(host)
        self.host = host
        self.root = root if root is not None else host.rootObject()
        self.active = False
        host.installEventFilter(self)

    def begin(self):
        if QGuiApplication.platformName().startswith("wayland"):
            self.root.pickDesktopColor()
            return
        self.active = True
        self.host.grabMouse(Qt.CrossCursor)
        self.host.grabKeyboard()
        self.notice.emit(t("点击屏幕上的颜色，Esc 或右键取消。"))

    def finish(self):
        self.active = False
        self.host.releaseMouse()
        self.host.releaseKeyboard()
        self.notice.emit("")

    def eventFilter(self, obj, event):
        if not self.active:
            return False
        kind = event.type()
        if kind == QEvent.Hide:
            self.finish()
        if kind == QEvent.ShortcutOverride:
            event.accept()
            return True
        if kind == QEvent.KeyPress:
            if event.key() == Qt.Key_Escape:
                self.finish()
            return True
        if kind == QEvent.MouseButtonRelease:
            pos = event.globalPosition().toPoint()
            self.finish()
            if event.button() == Qt.LeftButton:
                screen = QGuiApplication.screenAt(pos)
                if screen:
                    local = pos - screen.geometry().topLeft()
                    pixel = screen.grabWindow(0, local.x(), local.y(), 1, 1)
                    if not pixel.isNull():
                        self.picked.emit(pixel.toImage().pixelColor(0, 0))
                        return True
                self.notice.emit(t("无法读取该处的屏幕颜色。"))
            return True
        return kind == QEvent.MouseButtonPress
